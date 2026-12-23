// Optional Machine Skill detail page: SI units, front-facing external spur pair.
const {Lab,MAT,GEO}=window.LabKit;
const P=__GEAR__, m=P.module/1000,w=P.width/1000,r=P.bore/2000;
const a=m*(P.z1+P.z2)/2, height=m*(Math.max(P.z1,P.z2)/2+4),size=Math.max(a*2+10*m,height*2,w+10*r);
const lab=new Lab({prompt:'外啮合直齿轮 · 方案验证',no:1,title:'传动级',sub:'齿数比与输出转速',size,view:{az:22,el:12,dist:2.1,target:[0,height,0]},cut:{a:[0,0,1],b:[0,1,0]}});
const center=m*(P.z1-P.z2)/4;
lab.mesh(GEO.rbox(2*a+8*m,2*m,w+9*r),MAT.steelDark(),{name:'底座',pos:[0,m,0],explode:[0,-height*.3,0]});
const parts=[P.z1,P.z2].map((teeth,j)=>{
  const x=center+(j-.5)*a;
  const wheel=lab.mesh(GEO.gear({teeth,module:m,width:w,bore:r}),j?MAT.steel():MAT.brass(),{name:j?'从动轮':'主动轮',pos:[x,height,0],explode:[0,0,w+5*r],label:j?'从动轮':'主动轮'});
  const shaft=lab.mesh(GEO.disc(r,w+8*r),MAT.stainless(),{name:'轴',pos:[x,height,0],explode:[0,0,-w-5*r]});shaft.rotation.x=Math.PI/2;
  for(const side of [-1,1]){
    const z=side*(w/2+2*r),b=Math.min(1.55*r,a*.235,(height-2*m)*.8);
    const bearing=lab.mesh(GEO.tube(b,r,2*r),MAT.steelDark(),{name:'轴承示意',pos:[x,height,z],explode:[0,0,side*(w+3*r)]});bearing.rotation.x=Math.PI/2;
    lab.mesh(GEO.rbox(2*b,height-b-2*m,2*r),MAT.castIron(),{name:'支座',pos:[x,(height-b+2*m)/2,z],explode:[0,-height*.25,side*(w+3*r)]});
  }
  return wheel;
});
const max=P.rpm*P.z2/P.z1/P.ratio;
lab.hero({label:'从动轮转速',unit:'r/min',max:max*P.z1/P.z2});
const input=lab.slider({id:'rpm',label:'本级输入',min:0,max,value:max,unit:'r/min',ends:['停止','额定']});
let angle=0;
lab.onTick(dt=>{angle+=dt*input.value*Math.PI/30/Math.max(1,max/30);parts[0].rotation.z=angle;parts[1].rotation.z=(P.z2%2?0:Math.PI/P.z2)-angle*P.z1/P.z2;lab.setHero(input.value*P.z1/P.z2,{state:input.value?'运行':'停止',sub:`a = ${(a*1000).toFixed(2)} mm · i = ${(P.z2/P.z1).toFixed(3)}`})});
lab.how('其余级等效置于本级之前。画面按最高约 30 r/min 慢放，数值未缩放；近似齿廓，不作啮合及强度验收。',['a = m(z₁+z₂)/2','i = z₂/z₁','n₂ = n₁/i']);
lab.start();
