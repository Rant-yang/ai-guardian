"""Explicit configuration preview and single-use confirmation; no automatic discovery writes."""
import hashlib
import re
from pathlib import Path
import secrets
import threading
import time
from .integrations import LOCK
from .config_files import check_path
from . import adapter_registry
from .installation_identity import configuration_scope
from .adapter_contracts import capabilities, native_adapter

SUPPORTED=adapter_registry.supported()


class PlanError(ValueError):
    """Only stable codes and catalog IDs cross the HTTP boundary."""
    def __init__(self,code,client=None):
        self.code=code
        self.client=client
        super().__init__(code)


class Onboarding:
    def __init__(self,home=None):
        self.home=Path(home) if home else Path.home()
        self.plans={}
        self.lock=threading.RLock()

    def target(self,client):
        return adapter_registry.target(client,self.home)

    def fingerprint(self,client):
        target=self.target(client)
        # Refuse redirects in any existing parent, not only in the leaf file.
        check_path(target)
        return (str(target.absolute()),hashlib.sha256(target.read_bytes()).hexdigest() if target.exists() else None)

    def operation(self,client,action):
        return adapter_registry.operate(client,action,self.home,bound_target=self.target(client))

    def _inspect(self,client):
        try:
            baseline=self.fingerprint(client)
            state=self.operation(client,'status')
        except (OSError,ValueError,TypeError) as exc:
            raise PlanError('config_unreadable',client) from exc
        return baseline,state

    def preview(self,clients,action='install',*,modes=None):
        if not isinstance(clients,list) or not clients or len(clients)>len(SUPPORTED) or any(not isinstance(c,str) or c not in SUPPORTED for c in clients) or len(set(clients))!=len(clients):
            raise ValueError('请选择受支持的客户端')
        if action not in ('install','uninstall'):raise ValueError('不支持的操作')
        with self.lock,LOCK:
            rows=[];baseline={}
            for client in clients:
                baseline[client],state=self._inspect(client)
                if action=='install' and state.get('hooks_disabled'):
                    raise PlanError('hooks_disabled',client)
                removable_semantic_conflict=(action=='uninstall' and bool(state.get('configuration_issues')) and not state.get('outdated'))
                if (state.get('conflict') or (state.get('outdated') and not state.get('upgrade_available'))) and not removable_semantic_conflict:
                    raise PlanError('config_conflict',client)
                installed=bool(state.get('installed'))
                preflight=adapter_registry.preflight(client,state)
                target=self.target(client)
                if not installed and not state.get('partial') and not state.get('upgrade_available') and client!='opencode' and target.exists() and re.search(r'guardian[\\/]+(?:codex_)?hook\.py',target.read_text(encoding='utf-8-sig')):
                    raise PlanError('other_installation',client)
                plugin=adapter_registry.descriptor(client).adapter in ('opencode-plugin','pi-extension')
                if action=='uninstall':
                    change='remove' if installed or state.get('partial') or state.get('outdated') else 'keep'
                elif state.get('upgrade_available'):change='upgrade'
                elif state.get('partial'):change='repair'
                elif installed:change='keep'
                elif baseline[client][1] is None:change='create'
                else:change='merge'
                label={'keep':'保留现有接入' if installed else '无须更改',
                       'create':'新建专用扩展文件' if plugin else '新建配置并加入 Guardian 钩子',
                       'merge':'备份并追加 Guardian 钩子','upgrade':'备份并升级兼容启动入口',
                       'repair':'备份并补齐接入配置','remove':'删除 Guardian 专用扩展' if plugin else '备份后仅移除 Guardian 钩子'}[change]
                mode=(modes or {}).get(native_adapter(client),'observe')
                if client=='deepseek-harness':
                    label={'create':'新建用户级 Cordis 补丁并注册 Guardian 插件',
                           'merge':'备份并加入 Guardian 插件','remove':'备份并移除 Guardian 插件注册'}.get(change,label)
                rows.append(dict(id=client,name=SUPPORTED[client],path=str(target),
                    change=label,change_kind=change,configured_mode=mode,
                    backup=change in ('merge','repair','upgrade') or (change=='remove' and not plugin),
                    warnings=preflight['warnings'],preflight=preflight,
                    installed=installed,requires_trust=adapter_registry.descriptor(client).requires_trust,restart_required=change!='keep',
                    adapter=adapter_registry.descriptor(client).adapter,
                    configuration_scope=configuration_scope(client,target),
                    capabilities=capabilities(native_adapter(client))))
            now=time.monotonic()
            self.plans={key:p for key,p in self.plans.items() if p['expiry']>now}
            # Browsing existing installations should not exhaust the pending write limit.
            no_change=all(row['change_kind']=='keep' for row in rows)
            if len(self.plans)>=16:
                idle=next((key for key,p in self.plans.items() if p['no_change']),None)
                if idle is None:raise PlanError('plan_capacity')
                self.plans.pop(idle)
            token=secrets.token_urlsafe(24)
            self.plans[token]=dict(clients=clients[:],action=action,baseline=baseline,expiry=now+300,no_change=no_change,
                                   modes={row['id']:row['configured_mode'] for row in rows if row['change_kind']!='keep'} if action=='install' else {})
            return dict(plan_id=token,expires_in=300,action=action,clients=rows,
                note='当前用户范围，可能影响多个项目和新会话。保留模型、API 和权限设置。')

    def apply(self,plan_id,confirmed,*,modes=None,protect_ack=False):
        if confirmed is not True or not isinstance(plan_id,str):raise ValueError('需要明确确认预览计划')
        with self.lock,LOCK:
            plan=self.plans.pop(plan_id,None)
            if not plan or plan['expiry']<=time.monotonic():raise PlanError('plan_expired')
            for client,previous in plan['modes'].items():
                if (modes or {}).get(native_adapter(client),'observe')!=previous:
                    raise PlanError('mode_changed',client)
                if previous=='protect' and protect_ack is not True:
                    raise PlanError('protect_ack_required',client)
            # Verify ALL files before changing ANY file.
            for client in plan['clients']:
                try:current=self.fingerprint(client)
                except (OSError,ValueError) as exc:raise PlanError('config_unreadable',client) from exc
                if current!=plan['baseline'][client]:raise PlanError('config_changed',client)
            results=[]
            for client in plan['clients']:
                try:
                    if self.fingerprint(client)!=plan['baseline'][client]:
                        results.append(dict(id=client,state='failed',message='此配置在执行期间发生变化，未修改；请重新预览'));continue
                    state=self.operation(client,'status')
                    if plan['action']=='install' and state.get('installed') and not state.get('partial'):
                        results.append(dict(id=client,state='preserved',message='已有接入保留；仍需真实动作验证',preflight=adapter_registry.preflight(client,state)));continue
                    if plan['action']=='uninstall' and not state.get('installed') and not state.get('partial') and not state.get('outdated'):
                        results.append(dict(id=client,state='preserved',message='未发现 Guardian 接入，无须更改'));continue
                    self.operation(client,plan['action'])
                    checked=self.operation(client,'status')
                    complete=(bool(checked.get('installed')) and not checked.get('partial')) if plan['action']=='install' else not checked.get('installed') and not checked.get('partial')
                    if checked.get('conflict') or checked.get('outdated') or not complete:
                        results.append(dict(id=client,state='uncertain',message='写入后未确认达到预期接入状态；请重新预览核对，不自动回滚其他配置'));continue
                    results.append(dict(id=client,state='configured' if plan['action']=='install' else 'removed',
                        preflight=adapter_registry.preflight(client,checked),
                        message='配置完成；等待客户端信任/重启及真实事件验证' if plan['action']=='install' else '已移除 Guardian 项；其他配置保留'))
                except Exception:
                    try:changed=self.fingerprint(client)!=plan['baseline'][client]
                    except Exception:changed=True
                    results.append(dict(id=client,state='uncertain' if changed else 'failed',
                        message='操作中断且文件可能已变更；请重新预览核对，其他结果独立保留' if changed else '该客户端配置失败，文件未变更；请检查冲突，其他结果独立保留'))
            incomplete=[row['id'] for row in results if row['state'] in ('failed','uncertain')]
            return dict(results=results,execution_verified=False,incomplete_clients=incomplete,
                        status='partial' if incomplete and len(incomplete)<len(results) else 'incomplete' if incomplete else 'completed',
                        automatic_rollback=False)
