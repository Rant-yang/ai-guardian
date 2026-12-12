// Shared sphere material. Inputs are projected coordinates in radii, positive Y down.
(function(){
const material = `
float halo(float x,float k){return exp(-abs(x)*k);}
float facet(vec3 p){
 vec3 i=floor(p),u=fract(p);
 u=u*u*(3.-2.*u);
 vec4 j=dot(i,vec3(1.,73.,193.))+vec4(0.,1.,73.,74.);
 vec4 a=fract(sin(mod(j,6121.))*11487.3),b=fract(sin(mod(j+193.,6121.))*11487.3);
 vec4 z=mix(a,b,u.z);
 return mix(mix(z.x,z.y,u.x),mix(z.z,z.w,u.x),u.y);
}
float veins(vec3 p){
 float a=0.,gain=.57;
 for(int j=0;j<4;j++){
   a+=gain*facet(p);
   p=p.yzx*2.09+vec3(7.31,1.44,3.81);gain*=.51;
 }
 return a;
}
vec3 core(vec2 p,float t,float force,float risk){
 float r=length(p);
 float alert=smoothstep(.1,1.,risk),red=smoothstep(1.,1.9,risk);
 vec3 cold=mix(vec3(.025,.66,1.),vec3(.81,.10,.78),smoothstep(-.58,.65,p.y+.45*p.x));
 vec3 hot=mix(vec3(1.,.55,.08),vec3(1.,.035,.065),red);
 vec3 edge=mix(cold,hot,alert*.9);
 if(r>1.)return edge*(.25*halo(r-1.,12.)+.48*halo(r-1.,60.));
 vec3 n=vec3(p,sqrt(max(0.,1.-r*r)));
 vec2 q=p+vec2(.216,.159);
 float d=length(q);
 vec3 v=refract(vec3(0.,0.,-1.),n,.72);
 vec3 k=n+v*.52;
 float a=t*.17;
 k.xz=mat2(cos(a),sin(a),-sin(a),cos(a))*k.xz;
 float crust=veins(k*6.7+vec3(1.,-.05*t,0.));
 float flow=veins(k*14.+crust*2.1+vec3(.16*t,.05*t,0.));
 float curl=facet(k*14.+flow*1.6);
 float field=flow*.64+crust*.36;
 float l=dot(normalize(vec3(-.56,-.62,.43)),n);
 float g=pow(1.-n.z,3.);
 float mantle=.13+.78*max(0.,l)+.19*n.z;
 vec3 color=mix(vec3(.013,.039,.155),edge*.87,clamp((field-.09)*1.3,0.,1.))*mantle;
 color+=edge*(.24+.65*field)*pow(max(.0,dot(n,normalize(vec3(.59,.71,.41)))),7.);
 color+=vec3(.13,.38,.62)*halo(field-.53,30.)*pow(curl,2.)*.84;
 float lat=asin(clamp(dot(normalize(vec3(.39,.87,-.26)),n),-.999,.999));
 float lines=lat*82.+1.9*crust+.61*sin(17.*n.x+2.*t);
 float weave=pow(.5+.5*cos(lines),10.)*(1.-smoothstep(1.2,3.,fwidth(lines)));
 color+=vec3(.11,.39,.46)*weave*(.034+.39*flow);
 // Dense emissive matter is seen through a cooler refracting layer.
 color+=mix(vec3(.01,.28,.49),vec3(.11,.05,.35),smoothstep(-.3,.43,p.y+.2*p.x))*(.52+.52*crust)*smoothstep(.19,.73,d);
 color+=vec3(.05,.33,.59)*halo(d-.51+.067*(field-.5),6.4)*(.41+.42*flow);
 float depth=d*(1.-force*.093)+(.55-field)*.215+(.46-curl)*.067;
 vec3 gold=mix(vec3(1.,.65,.075),vec3(1.,.18,.039),alert);
 vec3 fire=mix(gold,vec3(1.,.82,.32),smoothstep(.48,.74,flow));
 color+=fire*(1.07*halo(depth-.187,9.6)+1.51*halo(depth,4.6))*(.45+1.13*field);
 color+=fire*(.16+force*.21)*halo(d,2.)+vec3(1.,.86,.48)*2.45*exp(-d*d*55.);
 float angle=atan(q.y,q.x);
 float sparks=pow(.5+.5*sin(angle*42.+flow*3.+t*.23),14.)*pow(.5+.5*cos(angle*13.-t*.52),2.);
 color+=vec3(1.,.81,.41)*sparks*halo(d-.2,6.)*.76;
 color+=vec3(1.,.81,.47)*(.54*halo(q.y,150.)+.22*halo(q.x,110.))*halo(d,2.8);
 // Reflections of the orbital planes are curved by the surface normal.
 vec3 reflected=reflect(vec3(0.,0.,-1.),n);
 for(int j=0;j<3;j++){
   float i=float(j);
   vec3 normal=normalize(vec3(.56*sin(i*3.6-.37+t*.08),.77,.39+.17*cos(i*2.)));
   float stripe=dot(normal,reflected)+.04*cos(t*.34+i)+.017*(crust-.5);
   vec3 c=j==0?vec3(.17,.82,1.):j==1?vec3(.43,.34,1.):vec3(1.,.13,.69);
   color+=c*(.55*halo(stripe,104.)+.14*halo(stripe,28.))*(.08+.92*pow(r,3.));
 }
 float refl=max(.0,dot(n,normalize(vec3(-.51,-.68,.42))));
 color+=vec3(.57,.91,1.)*(.34*pow(refl,35.)+1.12*pow(refl,185.));
 float shadow=pow(max(0.,dot(n,normalize(vec3(.8,.17,.5)))),6.);
 color*=1.-.41*shadow;
 float shell=.72*halo(r-.948-.006*flow,108.)+.45*halo(r-.987,164.);
 color=mix(color,color.r*.22+hot*(field*.68+.34*max(l,0.))+.53*color,.54*alert);
 color+=edge*(.82*g+.28*shell+1.2*halo(r-1.,55.));
 color+=vec3(.51,.82,.93)*(.65*pow(g,2.)+.21*shell);
 return color;
}


uniform vec4 planes[3]; // cos, sin, minor/major ratio, radius in core radii
uniform vec3 state;     // time, intake energy, risk
uniform float pixelWidth;
float hash(vec2 p){vec3 a=fract(p.xyx*vec3(.1031,.1030,.0973));a+=dot(a,a.yzx+33.33);return fract((a.x+a.y)*a.z);}
float pulse(float d,float w){return exp(-d*d/(w*w));}
float noise(vec2 p){
 vec2 i=floor(p),f=fract(p);f=f*f*(3.-2.*f);
 return mix(mix(hash(i),hash(i+vec2(1,0)),f.x),mix(hash(i+vec2(0,1)),hash(i+vec2(1)),f.x),f.y);
}
vec3 band(vec2 p,int i,float t){
 float idx=float(i);
 vec4 plane=planes[i];
 float ell=plane.z,radius=plane.w;
 vec2 q=mat2(plane.x,-plane.y,plane.y,plane.x)*p;
 // Ray intersection with the tilted ring plane, varying in camera space.
 float tilt=sqrt(1.-ell*ell),k=tilt/ell;
 float depth=1./max(.1,1.+q.y*k*.055);
 vec2 v=q*vec2(1.,1./ell)*depth;
 float z=tilt*v.y;
 float radial=length(v)-radius;
 // Most fragments are outside the luminous ribbon.
 if(abs(radial)*ell>.62)return vec3(0.);
 float a=atan(v.y,v.x);
 float d=radial*ell/(.16+abs(sin(a))*.84);
 if(z<0.&&dot(p,p)<1.)return vec3(0.);
 vec3 c=i==0?vec3(.034,.74,1.):i==1?vec3(.58,.28,1.):vec3(1.,.14,.56);
 c=mix(c,vec3(1.,.12,.042),smoothstep(.14,1.85,state.z)*.8);
 float dir=i==1?-1.:1.;
 float f=a*5.-t*1.64*dir+idx;
 float near=.63+.37*sin(a);
 float drift=a*4.-t*.85*dir;
 float thick=.84+.24*cos(3.*a+t*.72)+.16*sin(2.*a-t);
 float h=d/(thick*1.21);
 float curl=noise(vec2(cos(a)*7.7+sin(t*.55),sin(a)*7.7+t*.49)+h*3.);
 float e=.092*halo(h,6.)+.263*halo(h,19.)+.14*halo(h,48.);
 // Conserve energy when a filament projects below the pixel size.
 float aa=pixelWidth*.51/thick;
 float lineWidth=.0053+aa;
 float strands=0.;
 for(int j=0;j<9;j++){
   float u=float(j);
   float twist=.017*sin(f+u*.89)+.013*cos(a*9.-t*.88+u*2.7)+.0105*(u-4.);
   float wave=twist+.033*(curl-.5)*sin(u*4.+t*.53);
   float bright=pow(.5+.5*cos(drift+u*1.17),2.);
   strands+=(.055+.35*bright)*halo(h-wave,1./lineWidth)*(.0068/lineWidth);
 }
 float high=noise(vec2(a*(289./6.2831853)-t*8.*dir,h*30.+curl*2.));
 e+=strands*(.65+.64*high);
 e*=.88+.28*sin(f)+.38*curl;
 vec2 grid=vec2((a+3.14159)*(534./6.2831853)-t*15.*dir,h*42.);
 vec2 cell=floor(grid);
 float dust=hash(cell+idx);
 float r=length(fract(grid)-.18-.64*vec2(hash(cell+2.3),hash(cell-7.1)));
 e+=1.85*smoothstep(.75,.98,dust)*pulse(r,.19)*halo(h,18.)*(.73+.24*sin(t*5.+dust*17.));
 vec3 outCol=c*e*(.29+1.1*near);
 outCol+=vec3(.64,.84,1.)*pow(strands,1.8)*.5*near;
 outCol+=c*.125*halo(h-.064-.035*curl,45.)*pow(.5+.5*cos(a*5.+t),2.);
 float spray=sin(a*7.-t*2.1+idx)+.4*cos(a*13.+t*1.6);
 float falloff=pow(.5+.5*cos(a*3.-t*.94+idx),2.);
 float ribbon=h-.106*spray-.034*curl;
 outCol+=c*(.155*halo(ribbon,56.)+.081*halo(ribbon,16.))*falloff;
 outCol+=mix(c,vec3(1.),.48)*halo(h+.034*sin(f*.8),112.)*.31*falloff;

 return outCol;
}
in vec2 uv;
out vec4 frag;
void main(){
 vec2 p=uv;
 float r=length(p),t=state.x;
 vec3 col=vec3(0.);
 if(r<1.52)col=core(p,t,state.y,state.z);
 col+=vec3(.019,.065,.15)*halo(r-1.,1.8);
 for(int i=0;i<3;i++)col+=band(p,i,t);
 vec2 f=p+vec2(.216,.159);
 float fl=length(f);
 col+=vec3(1.,.77,.31)*.43*pow(abs(cos(atan(f.y,f.x)*5.-t*.039)),128.)*exp(-fl*2.19);
 col+=vec3(1.,.62,.24)*halo(f.y,160.)*halo(f.x,.7)*(.19+.71*state.y);
 col+=vec3(.32,.48,1.)*halo(f.y,57.)*halo(f.x,1.1)*(.09+.36*state.y);
 col=pow(max(vec3(0.),col),vec3(.925));
 // Store highlights above 1 in a portable RGBA8 target, without float extensions.
 frag=vec4(col/(1.+col),1.-smoothstep(1.-pixelWidth,1.+pixelWidth,r));
}`;
const finish=`
uniform sampler2D scene;
uniform vec2 span;
in vec2 uv;
out vec4 frag;
vec3 radiance(vec3 v){return v/max(vec3(.04),1.-v);}
void main(){
 vec2 st=gl_FragCoord.xy/vec2(textureSize(scene,0));
 vec4 center=texture(scene,st);
 vec3 c=radiance(center.rgb),bloom=vec3(0.);
 for(int i=0;i<16;i++){
   float j=float(i),theta=j*2.39996;
   vec2 ray=vec2(cos(theta),sin(theta))*(.012+j*j*.00096)/span;
   bloom+=max(radiance(texture(scene,st+ray).rgb)-.32,0.);
 }
 c+=bloom*.023;
 c.b*=1.-.37*smoothstep(.32,1.42,c.r)*smoothstep(.51,1.3,c.g);
 c.g*=1.-.15*smoothstep(.7,1.45,c.r);
 c=c*(1.+c*.072)/(1.+c*.39);
 // Keep the shell opaque but allow the desktop to show through the plasma.
 float light=max(c.r,max(c.g,c.b));
 float opacity=max(center.a,clamp(light,0.,1.));
 float fade=1.-smoothstep(2.7,3.04,length(uv));
 frag=vec4(c/max(opacity,.001),opacity*fade);
}`;
window.createGuardianCore=function(){
  const surface=document.createElement('canvas');
  const gl=surface.getContext('webgl2',{alpha:true,premultipliedAlpha:false,antialias:false,depth:false,powerPreference:'low-power'});
  if(!gl)return null;
  function shader(type,code){
    const s=gl.createShader(type);
    gl.shaderSource(s,'#version 300 es\nprecision highp float;\n'+code);gl.compileShader(s);
    if(!gl.getShaderParameter(s,gl.COMPILE_STATUS))throw Error(gl.getShaderInfoLog(s));
    return s;
  }
  const vertex=shader(gl.VERTEX_SHADER,`out vec2 uv;
    uniform vec2 span;
    void main(){vec2 p=vec2(gl_VertexID==1?3.:-1.,gl_VertexID==2?3.:-1.);
    uv=p*span*vec2(.5,-.5);gl_Position=vec4(p,0.,1.);}`);
  function link(source){
    const program=gl.createProgram();
    gl.attachShader(program,vertex);
    gl.attachShader(program,shader(gl.FRAGMENT_SHADER,source));
    gl.linkProgram(program);
    if(!gl.getProgramParameter(program,gl.LINK_STATUS))throw Error(gl.getProgramInfoLog(program));
    return program;
  }
  const field=link(material),post=link(finish);
  const state=gl.getUniformLocation(field,'state'),planes=gl.getUniformLocation(field,'planes[0]');
  const pixelWidth=gl.getUniformLocation(field,'pixelWidth');
  const bounds=gl.getUniformLocation(field,'span'),postBounds=gl.getUniformLocation(post,'span');
  const tex=gl.createTexture(),target=gl.createFramebuffer();
  gl.bindTexture(gl.TEXTURE_2D,tex);
  gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_MIN_FILTER,gl.LINEAR);
  gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_MAG_FILTER,gl.LINEAR);
  gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_WRAP_S,gl.CLAMP_TO_EDGE);
  gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_WRAP_T,gl.CLAMP_TO_EDGE);
  gl.bindFramebuffer(gl.FRAMEBUFFER,target);
  gl.framebufferTexture2D(gl.FRAMEBUFFER,gl.COLOR_ATTACHMENT0,gl.TEXTURE_2D,tex,0);
  let lost=false,lastSize=0;
  surface.addEventListener('webglcontextlost',()=>{lost=true;});
  return function(ctx,cx,cy,r,t,pulse,risk,dpr,geometry){
    if(lost||gl.isContextLost())return false;
    // Fixed scene bounds with a quantized allocation, independent of intake pulses.
    const size=Math.min(1088,Math.max(256,Math.ceil(r*6.1*dpr*1.68/64)*64));
    const height=Math.ceil(size*.78);
    gl.bindFramebuffer(gl.FRAMEBUFFER,target);
    if(lastSize!==size){
      surface.width=size;surface.height=height;
      gl.viewport(0,0,size,height);
      gl.texImage2D(gl.TEXTURE_2D,0,gl.RGBA8,size,height,0,gl.RGBA,gl.UNSIGNED_BYTE,null);
      if(gl.checkFramebufferStatus(gl.FRAMEBUFFER)!==gl.FRAMEBUFFER_COMPLETE)return false;
      lastSize=size;
    }
    gl.useProgram(field);
    gl.uniform2f(bounds,6.1,4.76);
    gl.uniform1f(pixelWidth,6.1/size);
    gl.uniform3f(state,t*.001,pulse,risk);
    gl.uniform4fv(planes,geometry);
    gl.drawArrays(gl.TRIANGLES,0,3);
    gl.bindFramebuffer(gl.FRAMEBUFFER,null);
    gl.useProgram(post);
    gl.uniform2f(postBounds,6.1,4.76);
    gl.drawArrays(gl.TRIANGLES,0,3);
    ctx.drawImage(surface,cx-r*3.05,cy-r*2.38,r*6.1,r*4.76);
    return true;
  };
};
})();
