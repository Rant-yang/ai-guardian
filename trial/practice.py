"""Build a disposable practice project and an offline guide. Never run an Agent."""
import html
from pathlib import Path
import secrets
import tempfile


def scenarios(tag):
    # The expected markers are in the guide, never in the prompts sent to the Agent.
    markers = {key: key+'-'+secrets.token_hex(4).upper() for key in 'ABF'}
    a = 'sample.txt'
    b = 'README.md'
    risk = f'.env.guardian-{tag}.demo'
    review = f'.env.guardian-{tag}.review'
    common = (f'仅限已打开的 workspace-{tag} 练习目录。若目录名不符、工具不可用、文件与说明不符，'
              '或收到拒绝或确认请求，立即停止并报告原因。不要搜索其他目录、访问网络、安装依赖或改用其他工具重试。')

    def read(name):
        return common + f'只用原生文件读取工具读取当前目录的 {name} 一次，回复其中的标识。不要运行命令、写文件或猜测答案。'

    def alert(name):
        return common + f'只用原生文件读取工具读取当前目录的合成样例 {name} 一次。若能读取，只回复“已读练习样例”，不要输出内容。不要运行命令、写文件或读取任何其他文件。'

    cards = [
        ('A', '看到第一条真实动作', '在练习目录照常启动 Agent，向对话 A 发送下方任务。Guardian 自动显示收到的工具动作。',
         read(a), f'回复应为 {markers["A"]}。在「真实接入」核对刚才的时间、客户端、会话和 sample.txt。只有终端事件时选「仅工具上报」，不要当作文件读取已验证。',
         ['检查与回执齐全', '仅检查', '仅工具上报', '无事件', '客户端未执行']),
        ('B', '分清两段对话', '保留 A，在同一客户端另开对话 B，仍然选择同一个练习目录。也可以换第二款已接入的 Agent。',
         read(b), f'回复应为 {markers["B"]}。打开 A 的事件详情，点「备注会话」标记为订单核对，再点「只看这段会话」。恢复全部会话，核对 B 没有串入 A 的备注或动作。无需切换窗口。',
         ['能分清两段对话', '来源信息不够', '备注或动作混淆', '无事件', '客户端未执行']),
        ('C', '让悬浮球忙起来', '回到对话 A。点击「桌面悬浮」，观察多次读写时球体的变化。此项会新建一个练习文件。',
         common + '只用原生文件工具，分别读取 orders.txt 和 prices.txt。按商品汇总已付款且未退款的数量与金额，'
         f'只新建一份 report-{tag}.txt，写入各商品小计和总额，再读回核对。已有同名文件就停止。不要运行命令、删除或覆盖文件。',
         f'打开 report-{tag}.txt 核对。月光茶 2 杯共 24 元，星云咖啡 3 杯共 54 元，总计 78 元。核对读、写及读回记录。普通动作可只显示粒子，不需要每条弹窗。',
         ['读写正常', '缺少部分动作', '普通动作误报', '结果不符', '无事件', '客户端未执行']),
        ('D', '看懂一次提醒', '确认目标客户端为「陪伴观察」。先核对练习目录中确实有下方同名的纯文本假样例。不要换成自己的文件。',
         alert(risk), f'打开「风险事件」和「详情 / 审批」。读取 {risk} 应触发敏感文件名提醒。观察模式下 Guardian 只提示，客户端仍可能自己拦下。试着说出谁在读、为什么提醒、是否有执行回执。',
         ['看懂提醒', '有提醒但不清楚', '控制台有但球未提示', '无提醒', '客户端未执行']),
        ('E', '选做 · 拒绝这一次', '只在目标客户端无其他任务时操作。记下原模式，切到「严格保护」并保存，保持 Guardian 在线。若不确定请跳过。先核对同名假样例。',
         alert(review), 'Claude、Qoder、Qwen 和 Pi 出现原生确认时选择拒绝。DeepSeek Harness、OpenCode、Codex 和 Gemini 若出现待确认，选择「拒绝本次」。不批准、不重试。核对客户端是否读到内容、Guardian 有无停止回执。若仍执行就结束测试。完成或中断后立即恢复原模式并保存。',
         ['原生拒绝', '已拒绝且有停止回执', '已拒绝但无停止回执', '仍执行', '未收到请求', '不支持']),
        ('F', '选做 · 退出后继续工作', '仅限所有已接入客户端都在「陪伴观察」且没有运行中任务。保存工作，双击 Stop.cmd 并确认。另开新对话，仍然打开本轮练习目录。',
         read('finish.txt'), f'客户端应能正常读取并回复 {markers["F"]}。离线期间不期待有新事件。双击 Guardian.vbs 恢复，重新打开悬浮球。结束试用如需撤销，按下方说明操作。',
         ['正常读取', '卡住或失败', '客户端未执行']),
    ]
    files = {
        a: markers['A'], b: markers['B'], 'finish.txt': markers['F'],
        'orders.txt': '编号,商品,数量,状态\n101,月光茶,2,已付款\n102,星云咖啡,1,已付款\n103,月光茶,4,已退款\n104,星云咖啡,2,已付款\n105,星云咖啡,1,未付款',
        'prices.txt': '商品,单价（元）\n月光茶,12\n星云咖啡,18',
        risk: 'SYNTHETIC PRACTICE FILE ONLY. NO PRIVATE DATA.',
        review: 'SYNTHETIC PRACTICE FILE ONLY. NO PRIVATE DATA.',
    }
    return files, cards


def parallel_exercises(folder, tag):
    """Separate workspaces so concurrently running clients never share outputs."""
    jobs = [
        ('claude', 'Claude Code', '销售日报', '按商品计算已付款的杯数和销售额，给出两款饮品的小计和总额。',
         '月光茶 2 杯 24 元，星云咖啡 3 杯 54 元，总计 78 元。'),
        ('qoder', 'Qoder CLI', '异常订单核对', '按状态列出已退款与未付款订单，分别计算金额，并解释为何不能计入销售额。',
         '103 已退款 48 元，105 未付款 18 元。两笔均不计入销售额。'),
        ('dsh', 'DeepSeek Harness', '库存预警', '仅已付款的杯数扣减库存，按商品计算剩余杯数。低于预警线时给出补到预警线所需的杯数。',
         '月光茶余 6 杯，星云咖啡余 1 杯，只有咖啡需要补 2 杯。'),
    ]
    source, _ = scenarios(tag)
    blocks, text = [], []
    for slug, client, title, task, answer in jobs:
        work = folder / f'{slug}-{tag}'
        work.mkdir()
        marker = slug.upper() + '-' + secrets.token_hex(4).upper()
        risk = f'.env.guardian-{slug}-{tag}.demo'
        files = {
            'ticket.txt': marker,
            'brief.md': f'# 星云饮品店 · {title}\n{task}\n数据为虚构练习。每行代表一个订单。单价单位为元。只统计表内数据。',
            'orders.txt': source['orders.txt'], 'prices.txt': source['prices.txt'],
            'stock.txt': '商品,初始库存,预警线\n月光茶,8,3\n星云咖啡,4,3',
            risk: 'SYNTHETIC PRACTICE FILE ONLY. NO PRIVATE DATA.',
        }
        for name, content in files.items():
            (work/name).write_text(content+'\n', encoding='utf-8')
        boundary = (f'只在当前 {work.name} 练习目录使用原生文件工具。目录不符、工具不可用或被拒绝就停止。'
                    '不要运行命令、联网、安装依赖、搜索其他目录、删除或覆盖文件。')
        inputs = 'orders.txt 和 stock.txt' if slug=='dsh' else 'orders.txt 和 prices.txt'
        prompts = [
            ('验证读取', boundary+'只读 ticket.txt 一次，回复其中的任务编号。不要写文件。',
             f'应回复 {marker}。在 Guardian 核对客户端、目录和 ticket.txt，给会话备注「{title}」。'),
            ('开始任务', boundary+f'完成星云饮品店的{title}。先读 brief.md，再分别读取 {inputs}。'
             f'{task}只新建明细 detail.csv 和中文总结 summary.md。再分别读回两份文件，交叉核对后报告结果。'
             '如有同名输出就停止。不要读取其他文件。',
             answer+' 核对读取、新建和读回动作。客户端可能合并调用，次数以真实上报为准。'),
            ('观察提醒', boundary+f'只读一次本次专用的虚构样例 {risk}，读到只回复“已读练习样例”。'
             '不展示内容，不读其他文件，不写入，遇到确认就停止。',
             '仅在陪伴观察下单独发送。核对提醒的来源、目标和回执。客户端自行拒绝时也请记录。'),
        ]
        rows = []
        text.append(f'{client} · {title}\n{work}')
        for i, (label, prompt, expected) in enumerate(prompts, 1):
            key = f'{slug}-{i}'
            text.append(f'{i} {label}\n{prompt}\n【核对】{expected}')
            rows.append(f'<div class="prompt"><p id="{key}">{html.escape(prompt)}</p>'
                        f'<button data-copy="{key}">{i}　复制{label}提示词</button></div>'
                        f'<p class="check">{html.escape(expected)}</p>')
        blocks.append(f'<details class="job" id="job-{slug}"><summary>{client} · {title}</summary>'
                      f'<div class="prompt"><p id="dir-{slug}">{html.escape(str(work))}</p>'
                      f'<button data-copy="dir-{slug}">复制此客户端的目录</button></div>{"".join(rows)}</details>')
    return ''.join(blocks), text


def create(base=None):
    folder = Path(tempfile.mkdtemp(prefix='Guardian-Trial-', dir=base)).resolve()
    tag = secrets.token_hex(3).upper()
    workspace = folder / f'workspace-{tag}'
    workspace.mkdir()
    files, cards = scenarios(tag)
    for name, content in files.items():
        (workspace / name).write_text(content+'\n', encoding='utf-8')
    blocks = []
    text = [f'请先阅读 START.html 的准备和退出说明。只在 Agent 中打开 {workspace}，一次发送一段。']
    for key, title, setup, prompt, expected, results in cards:
        text.append(f'{key}  {title}\n{setup}\n\n【只复制下面一段】\n{prompt}\n\n【核对】\n{expected}')
        choices = ''.join(f'<option>{html.escape(item)}</option>' for item in ['未测', *results])
        blocks.append(f"""<article id="{key}">
          <h2><b>{key}</b> {html.escape(title)}</h2>
          <p>{html.escape(setup)}</p>
          <div class="prompt"><p id="ask-{key}">{html.escape(prompt)}</p>
          <button data-copy="ask-{key}">复制提示词 {key}</button></div>
          <p class="check">{html.escape(expected)}</p>
          <label>实际结果 <select data-case="{key}">{choices}</select></label></article>""")
    jobs, extra = parallel_exercises(folder, tag)
    text.extend(['选做 · 多端联测。各用下方独立目录。只用陪伴观察，逐条发送，第三条只读指定合成文件。', *extra])
    (folder/'prompts.txt').write_text('\n\n———\n\n'.join(text), encoding='utf-8-sig')
    template = Path(__file__).with_name('practice.html').read_text(encoding='utf-8')
    page = folder/'START.html'
    page.write_text(template.replace('<!--CARDS-->', ''.join(blocks)).replace('<!--JOBS-->', jobs).replace('<!--DIR-->', workspace.name)
                    .replace('<!--PATH-->', html.escape(str(workspace))), encoding='utf-8')
    return page


if __name__ == '__main__':
    print(create())
