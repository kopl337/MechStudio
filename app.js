'use strict';
const $=s=>document.querySelector(s), $$=s=>[...document.querySelectorAll(s)];
const esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const uid=()=>crypto.randomUUID().replaceAll('-','').slice(0,16);
const names={design:'方案与三维',route:'机构运动简图',analysis:'运动与受力分析',report:'选型与说明书',cad:'SolidWorks 建模',drawing:'二维图纸',film:'视频演示',slides:'答辩 PPT',control:'电控设计'};
const hints={design:'离线识别工位、行程、模数等关键词。接入模型后可用自然语言修订。',route:'按总传动比折算其余级，导出 SVG 主链简图。',analysis:'离线生成运动学/名义受力初算、运动采样和 CAE 任务卡；不自动启动 Adams/Abaqus/CalculiX。',report:'导出 Word 初算稿。未做全套疲劳、热平衡、寿命和目录核对。',cad:'生成参数计划与 Python 脚本。请在成果目录检查后手动执行，不自动操作 CAD。',drawing:'导出 DXF 示意底图与 AutoCAD 发布脚本。DWF 需另行执行并核验。',film:'在预览中录制 WebM；生成步骤会另存可独立播放的 HTML。仅为运动示意。',slides:'导出可编辑 PowerPoint，包含改进方案和减速器复算。'};
const kinds={feeder:'分度送料',gear:'齿轮减速',slider:'曲柄滑块',belt:'带式输送'};
const labels={rpm:'电机转速 r/min',power:'额定功率 kW',target:'目标输出 r/min',ratio:'总传动比',eff:'总效率（0～1）',service:'工况系数',torque:'工作需求扭矩 N·m',rated:'减速器额定扭矩 N·m',z1:'主动轮齿数',z2:'从动轮齿数',module:'模数 mm',width:'齿宽 mm',bore:'共用孔径 mm',stroke:'行程 mm',stops:'分度工位数'};
const option=(items,val)=>Object.entries(items).map(([k,v])=>`<option value="${esc(k)}" ${String(val)===k?'selected':''}>${esc(v)}</option>`).join('');
const button=(name,fn)=>{let b=document.createElement('button');b.textContent=name;b.onclick=fn;return b};
let id,s,meta,timer,toastTimer,rev=0,queue=Promise.resolve(),running=false;
let online=false,shared=true,config={all:{model:'',key:'',url:'https://api.openai.com/v1'}};
const current=()=>s.steps.find(t=>t.id===s.current);
const enabled=()=>s.steps.filter(t=>t.enabled);
const activeCfg=()=>online?config[shared?'all':s.current]:null;
function toast(text){let el=$('#toast');($('#dialog').open?$('#dialog'):document.body).append(el);el.textContent=text;el.hidden=false;clearTimeout(toastTimer);toastTimer=setTimeout(()=>el.hidden=true,4900)}
window.onunhandledrejection=e=>toast(e.reason.message||'操作失败');
async function api(path,extra={},file=null){
  const headers={'X-Studio':'1','Content-Type':file?'application/octet-stream':'application/json'};
  if(file) Object.assign(headers,{'File-Name':encodeURIComponent(file.name),Project:id,'Pdf-Password':encodeURIComponent(extra.password||'')});
  let r=await fetch(path,{method:'POST',headers,body:file||JSON.stringify({id,...extra})});
  if(!r.ok)throw Error('本地服务不可用，请重启软件');
  let obj=await r.json();if(obj.error)throw Error(obj.error);return obj.data;
}
function save(){
  if(running||!s||!id||!$('#landing').hidden)return Promise.resolve();
  scheduleContext();
  clearTimeout(timer);const data=structuredClone({id,state:s});$('#saved').textContent='正在保存…';
  queue=queue.catch(()=>{}).then(()=>api('save',data)).then(()=>$('#saved').textContent='已存本机');return queue;
}
function dirty(){clearTimeout(timer);$('#saved').textContent='修改中';timer=setTimeout(()=>save().catch(e=>toast(e.message)),450)}
function dialog(title,html){$('#dialog h2').textContent=title;$('#content').innerHTML=html;if(!$('#dialog').open)$('#dialog').showModal();return $('#content')}
function done(){ $('#dialog').close();render();return save() }
$('#close').onclick=()=>$('#dialog').close();
async function switchProject(pid){if(s)await save();let state=await api('load',{id:pid});resetLive();id=pid;s=state;s.p.projectType??='course';s.p.requirements??='';$('#msg').value='';$('#dialog').close();workspace();render()}
$('#projects').onclick=async()=>{
  await save();meta=await api('list');let c=dialog('我的项目','<p>按最近保存排序。每个项目有独立的资料与输出目录。</p>');
  for(const [pid,title] of meta.projects){let row=document.createElement('div');row.className='item';row.append(button(`${title} · ${pid.slice(0,5)}`,()=>switchProject(pid)));c.append(row)}
  c.append(button('＋ 新项目',landing));
};
$('#new').onclick=()=>landing();
const nativeWindow=window.chrome?.webview;
if(nativeWindow)nativeWindow.addEventListener('message',async event=>{
  if(event.data!=='closing')return;
  if(running||importing){
    nativeWindow.postMessage(confirm('任务仍在进行，退出会中止本次操作。确定退出？')?'saved':'cancel');return;
  }
  try{await save();nativeWindow.postMessage('saved')}catch{nativeWindow.postMessage('failed')}
});
$('#exit').onclick=async()=>{if(nativeWindow)return nativeWindow.postMessage('quit');await save();await api('exit');window.close()};
$('#outputs').onclick=()=>api('open',{outputKey:s.outputKey});
function go(k){if(k===s.current)return;s.current=k;render();$('article').scrollTop=0;return save()}
$('#next').onclick=()=>{const steps=enabled(),i=steps.indexOf(current());if(i+1<steps.length)return go(steps[i+1].id);return $('#history').onclick()};
function render(){
  const p=s.p,k=s.current,t=current();let i=enabled().indexOf(t);$('nav').innerHTML='';
  enabled().forEach((x,j)=>{let b=button('',()=>go(x.id));b.className=k===x.id?'active':'';b.innerHTML=`<b>${String(j+1).padStart(2,'0')}</b>${esc(x.name)}${s.stale?.includes(x.id)?'<em title="参数已变更 · 待复核" class="review">!</em>':s.history.some(h=>h.step===x.id)?'<em title="有历史版本">•</em>':''}`;$('nav').append(b)});
  $('#eyebrow').textContent=`STEP ${String(i+1).padStart(2,'0')}  /  ${t.name}`;$('#heading').textContent=p.title;
  $('#next').textContent=i+1===enabled().length?'查看全部版本':'下一步 →';
  projectFields(p);
  $('#special').innerHTML='';
  if(k==='drawing'&&p.kind!=='custom'){
    $('#special').innerHTML='<p>需要哪些二维图纸？</p>'+['小齿轮','大齿轮','输入轴','传动装配'].map(x=>`<label><input type="checkbox" value="${x}" ${p.drawings.includes(x)?'checked':''}>${x}</label>`).join('');
    $$('#special input').forEach(x=>x.onchange=()=>{p.drawings=$$('#special input:checked').map(a=>a.value);dirty()});
  }
  if(k==='film'&&p.kind!=='custom'){
    $('#special').innerHTML=`<label>改进分镜（每行 问题→改进）<textarea>${esc(p.improvements.join('\n'))}</textarea></label>`;
    $('#special textarea').oninput=e=>{p.improvements=e.target.value.split('\n').map(x=>x.trim()).filter(Boolean);dirty()};$('#special textarea').onchange=preview;
  }
  $('#notice').textContent=p.kind!=='custom'&&hints[k]?hints[k]:`输出 ${(t.format||'md').toUpperCase()} · 离线生成任务与复核表，接入模型后生成设计文稿。`;
  $('#msg').placeholder='补充约束，或告诉助手本次想修改的内容…';
  $('#run').textContent=running?'正在生成…':`${online?'调用模型':'本地生成'} · ${t.name} ↗`;
  $('#route').textContent=online?(activeCfg()?.model||'尚未配置该步骤'):'离线 · 本地模板';
  showFiles();showRecord();preview();renderInline();liveControls();drawContext();
}
async function preview(){
  let ticket=++rev,p=s.p;const stage=$('#stage');
  if(p.kind==='custom'||!hints[s.current])return briefView();
  $('#metrics').innerHTML=[['机构',kinds[p.kind]],['总传动比',p.ratio],['工作轴 r/min',+(p.rpm/p.ratio).toFixed(2)],['中心距 mm',+((p.z1+p.z2)*p.module/2).toFixed(2)]].map(([a,b])=>`<div><small>${a}</small><b>${esc(b)}</b></div>`).join('');
  try{
    let html=await api('preview',{state:{p,current:s.current}});if(ticket!==rev)return;
    if(s.current==='route')stage.innerHTML=`<img alt="传动路线" src="data:image/svg+xml;charset=utf-8,${encodeURIComponent(html)}">`;
    else if(s.current==='report')stage.innerHTML=`<pre>${esc(html)}</pre>`;
    else if(s.current==='analysis')stage.innerHTML=html;
    else{let frame=document.createElement('iframe');frame.setAttribute('sandbox','allow-scripts');frame.title='机构运动预览';frame.srcdoc=html.replace('<head>',`<head><script>window.STUDIO_EMBED=true;window.AUTO_FILM=${s.current==='film'}</script>`);stage.replaceChildren(frame)}
  }catch(e){if(ticket===rev)stage.textContent=e.message}
}
const readModes={images:'视觉读图',file:'整份原件',text:'文字摘录',off:'不读取'};
const pdfKeys=new Map();
function selection(f){return ($('#landing').hidden&&f.byStep?.[s.current])||{mode:f.mode||'text',span:f.span||''}}
function describeFile(f){const a=selection(f);return `${f.task?'任务书':'参考'} · ${f.name} · ${readModes[a.mode]}${f.pages&&['images','text'].includes(a.mode)?' 第 '+a.span+' 页':''}`}
function showFiles(){
  let area=$('#initialFiles')||$('#files');area.innerHTML='';s.files.forEach((f,j)=>{
    let el=document.createElement('div');el.className='file';let role=button(f.task?'任务':'参考',()=>{f.task=!f.task;showFiles();save()});role.className='role';role.title='点击切换任务书 / 参考资料';
    el.append(button('×',()=>{s.files.splice(j,1);pdfKeys.delete(f.id);showFiles();save()}),role,`${f.name} / ${f.pages?f.pages+' 页':f.count+' 段'}`);
    if(f.original){const a=selection(f);let control=button(`${readModes[a.mode]}${f.pages&&['images','text'].includes(a.mode)?' · 第 '+a.span+' 页':''}　设置 ↗`,()=>readingDialog(f));control.className='role readChoice';control.style.cssText='display:block;margin-top:6px;padding:5px 8px;white-space:normal';el.append(control)}
    else el.append(' · 旧版文字缓存，需重新导入才能看原件');area.append(el)
  });if($('#landing').hidden&&(s.p.kind==='custom'||!hints[s.current]))briefView()
}
function readingDialog(f){
  const inside=$('#landing').hidden,a=selection(f),modes={...readModes};if(!f.pages)delete modes.images;if(f.locked)delete modes.file;
  const box=dialog('模型读取方式',`<p>${esc(f.name)} · ${f.pages?f.pages+' 页 · ':''}${(f.size/1048576).toFixed(2)} MB</p>
    <label>读取范围<select id="scopeFile">${inside?`<option value="step">仅本步：${esc(current().name)}</option>`:''}<option value="all">所有步骤（覆盖本文件已有设置）</option>${inside?'<option value="reset">本步恢复默认</option>':''}</select></label>
    <label>发送方式<select id="readMode">${option(modes,a.mode)}</select></label>
    <div id="pageFields"><label>PDF 页序号（从 1 开始，非印刷页码）<input id="pageSpan" value="${esc(a.span)}" placeholder="如 2,5-8,26"></label></div>
    <p id="readTip"></p><div class="row"><button id="applyRead" class="primary">应用读取设置</button></div>`);
  const update=()=>{let mode=$('#readMode').value;$('#pageFields').hidden=!f.pages||!['images','text'].includes(mode);$('#readTip').textContent=({images:'执行步骤时将所选页面渲染为图片，直接交给视觉模型。一次请求合计最多 16 页。',file:'发送完整文件，包括其中的图片与元数据。需接口支持 Chat Completions 的 file 输入，附件合计上限 32 MB。整本教材可能产生较高费用。',text:'执行时读取本地文件的文字层，按关键词选取文字。扫描页请用视觉读图。',off:'本步不发送这份文件。先前生成的内容仍可能出现在历史记录中。'})[mode]};$('#readMode').onchange=update;update();
  if(f.pages){box.insertAdjacentHTML('beforeend',`<hr><div class="row"><label>本机预览 · 不调用模型<input type="number" id="peekN" min="1" max="${f.pages}" value="${parseInt(a.span)||1}"></label><button id="peek">看这一页</button></div><img hidden id="peekImg" style="width:100%" alt="所选 PDF 页面">`);
    $('#peek').onclick=async()=>{const img=$('#peekImg');const page=+$('#peekN').value;const password=unlock(f);img.src=await api('pagePreview',{file:f,page,password});img.hidden=false;img.scrollIntoView({block:'nearest'})};
  }
  $('#applyRead').onclick=async()=>{let scope=$('#scopeFile').value,mode=$('#readMode').value,span=$('#pageSpan').value.trim().replaceAll('，',',');
    if(scope!=='reset'&&f.pages&&['images','text'].includes(mode)){
      const nums=new Set();for(const token of span.split(',')){const m=token.match(/^\s*(\d+)(?:\s*[-–]\s*(\d+))?\s*$/);if(!m)return toast('请填写页码，例如 2,5-8');const x=+m[1],y=+(m[2]||x);if(x<1||x>y||y>f.pages)return toast('请检查页码范围');for(let i=x;i<=y;i++){nums.add(i);if(nums.size>16)return toast('一次最多选 16 页')}}
    }
    if(scope==='all'){Object.assign(f,{mode,span,byStep:{}})}else if(scope==='reset'){delete f.byStep?.[s.current]}else{f.byStep??={};f.byStep[s.current]={mode,span}}
    $('#dialog').close();showFiles();await save()
  };
}
function unlock(f){if(!f.locked)return '';let password=pdfKeys.get(f.id);if(!password){password=prompt(`请输入 ${f.name} 的 PDF 打开密码，仅用于本地读取`);if(!password)throw Error('已取消读取');pdfKeys.set(f.id,password)}return password}
function keysForStep(onlineRun){const list=s.files.filter(f=>f.locked&&(selection(f).mode==='text'||(onlineRun&&selection(f).mode==='images')));return Object.fromEntries(list.map(f=>[f.id,unlock(f)]))}
let importing=false;
function startImport(){
  if(importing||running){toast('请等待当前操作完成');return false}
  importing=true;for(const b of $$('#begin,#run,#projects,#new,#exit,.dropzone,.chooseOutput'))b.disabled=true;return true;
}
function endImport(){importing=false;for(const b of $$('#begin,#run,#projects,#new,#exit,.dropzone,.chooseOutput'))b.disabled=false}
function dropOn(zone,receive){
  zone.ondragover=e=>{if(!e.dataTransfer.types.includes('Files'))return;e.preventDefault();e.dataTransfer.dropEffect='copy';zone.classList.add('over')};
  zone.ondragleave=e=>{if(!zone.contains(e.relatedTarget))zone.classList.remove('over')};
  zone.ondrop=e=>{e.preventDefault();zone.classList.remove('over');const files=[...e.dataTransfer.files];if(files.length)receive(files);else toast('请拖入文件，不支持文件夹')};
}
for(const event of ['dragover','drop'])window.addEventListener(event,e=>{if(e.dataTransfer.types.includes('Files'))e.preventDefault()});
function outputControl(){
  const box=$('#startOutput')||$('#workOutput'),pid=id;
  const path=s.outputKey?s.outputPath||'原目录不可用，请重新选择':`${meta.projectsPath}\\${id}\\outputs`;
  box.innerHTML=`<b>成果输出位置</b><small title="${esc(path)}">${esc(path)}</small>`;
  const pick=button('选择文件夹…',()=>{
    if(importing)return;
    const panel=dialog('选择成果输出位置','<p>点击浏览，或粘贴已有文件夹的完整路径。确认后在其中新建本项目专属文件夹，不移动以前的版本。</p><label>保存到<input id="folderPath" placeholder="例如 D:\\机械课设"></label>');
    const input=$('#folderPath');
    const browse=button('浏览文件夹…',async()=>{if(importing)return;panel.inert=true;try{const path=await api('pickOutput');if(path)input.value=path}finally{panel.inert=false}});
    const ok=button('确认输出位置',async()=>{
      if(!input.value.trim())return toast('请选择或输入一个文件夹');
      panel.inert=true;
      try{const result=await api('confirmOutput',{path:input.value,title:$('#subject')?.value||s.p.title});if(id!==pid)return;
        s.outputKey=result.key;s.outputPath=result.path;await save();outputControl();$('#dialog').close();toast('新成果会保存到所选位置，旧版本不移动')
      }finally{panel.inert=false}
    });ok.className='primary';panel.append(browse,ok);input.focus();
  });pick.className='chooseOutput';box.append(pick);
  if(s.outputKey)box.append(button('恢复默认',async()=>{if(importing)return;delete s.outputKey;delete s.outputPath;await save();outputControl()}));
}
let isTask=true;
for(let tag of ['task','refs'])$('#'+tag).onclick=()=>{isTask=tag==='task';$('#upload').click()};
dropOn($('#task'),files=>addFiles(files,true));dropOn($('#refs'),files=>addFiles(files,false));
$('#upload').onchange=e=>{const list=[...e.target.files];e.target.value='';if(list.length)addFiles(list,isTask)};
async function addFiles(list,task){
  if(!startImport())return;
  const pid=id,errors=[];let count=0;
  function status(text){s.batchStatus=text;($('#startBatch')||$('#workBatch')).textContent=text}
  try{for(const [i,file] of list.entries()){
    if(pid!==id)break;
    status(`正在导入 ${i+1} / ${list.length} · ${file.name}`);
    try{
      if(!file.size)throw Error('空文件或文件夹');
      if(file.size>64*1024**2)throw Error('单个资料上限 64 MB');
      let f;
      try{f=await api('upload',{},file)}catch(err){if(!err.message.includes('PDF 需要正确'))throw err;let password=prompt(`${file.name}：请输入 PDF 打开密码（不保存）`);if(!password)throw Error('已跳过');f=await api('upload',{password},file);pdfKeys.set(f.id,password)}
      if(pid!==id)break;
      s.files.push({...f,task});count++;showFiles();
    }catch(err){errors.push(file.name+'：'+err.message)}
  }if(pid===id){status([`本批导入 ${count} / ${list.length} 份 · 点击类别可切换任务与参考`,...errors].join('\n'));await save()}}
  finally{endImport()}
}
$('#source').onclick=async()=>dialog('本步骤资料',`<p>附件按下列方式交给模型。此处只显示文字摘录（最多 14,500 字），查看扫描图请点击文件下方的读取设置。</p><pre>${esc(await api('sources',{state:s,message:$('#msg').value,passwords:keysForStep(false)}))}</pre>`);
$('#params').onclick=()=>{
  let c=dialog('传动与工况参数','<p>预置值仅供演示，不是任务书实测数据。总比包含图示直齿轮副；修改后请重新生成需要更新的成果。</p><div class="grid">'+Object.entries(labels).map(([k,label])=>`<label>${label}<input type="number" step="any" id="p_${k}" value="${s.p[k]}"></label>`).join('')+'</div>');
  for(const k of s.memory?.locks||[]){const el=$('#p_'+k);if(el){el.disabled=true;el.parentElement.prepend('已锁定 · ')}}
  let b=button('应用并复算',async()=>{let p={...s.p};for(let k in labels)p[k]=$('#p_'+k).valueAsNumber;await api('preview',{state:{p,current:'report'}});await markChanges(s.p,p);s.p=p;await done()});b.className='primary';c.append(b);
};
$('#flow').onclick=()=>editFlow(s.steps,steps=>{s.steps=steps;s.p.manualFlow=true;if(!current()?.enabled)s.current=enabled()[0].id;return done()},{level:s.p.level,current:s.current});
$('#library').onclick=async()=>{
  meta=await api('list');let c=dialog('技能库',`<p>内置技能随软件提供。新项目按步骤预选，可在流程编辑器更改。自定义技能放入下方目录，按「技能名 / SKILL.md」组织，或添加单个 .md。用户同名技能优先。</p><p>${esc(meta.path)}</p>`);
  c.append(button('打开内置目录 ↗',()=>api('openBundle')),button('打开自定义目录 ↗',()=>api('open',{skills:true})),button('刷新列表',$('#library').onclick));
  const desc={'machine-skill':'三维方案与演示','autocad-automation':'二维制图','solidworks-automation':'建模自动化','solidworks-vibecad':'参数化规划','solidworks-engineering-drawing':'工程图审查',pptx:'答辩演示 · PowerPoint',docx:'开题、说明书与论文 · Word'};
  for(let k of meta.skills)c.insertAdjacentHTML('beforeend',`<div class="item"><div class="row"><b>${esc(k)}</b>${esc(desc[k]||'')} <small>${meta.builtins.includes(k)?'随包内置':'本机扩展'}</small></div></div>`);
};
$('#prompt').onclick=async()=>{
  meta=await api('list');let t=current();let c=dialog(t.name+' · 指令',`<textarea rows="6" id="custom" placeholder="补充设计准则、输出格式、验证要求…">${esc(t.prompt)}</textarea><p>勾选后将随模型请求发送文本节选。每项最多 6,500 字，总量 18,000 字。</p>`+meta.skills.map(k=>`<label><input type="checkbox" value="${esc(k)}" ${t.skills.includes(k)?'checked':''}>${esc(k)}</label>`).join(''));
  c.append(button('保存指令',()=>{t.prompt=$('#custom').value;t.skills=$$('#content input:checked').map(x=>x.value);return done()}));
};
$('#models').onclick=$('#switch').onclick=()=>{
  let c=dialog('模型与 Key',`<label><input type="checkbox" id="on" ${online?'checked':''}> 启用模型调用（取消后只用本地模板）</label><p>支持 OpenAI 兼容 Chat Completions。配置仅保留在当前窗口内，所有项目共享；不写入项目。地址填到 /v1 或完整接口。</p>`);
  function form(key){let v=config[key]||{url:config.all.url};return `<div data-key="${key}"><label>模型<input autocomplete="off" value="${esc(v.model)}" placeholder="模型 ID"></label><label>Key<input type="password" autocomplete="new-password" placeholder="API Key"></label><label>接口地址<input value="${esc(v.url)}"></label><label><input type="checkbox" ${v.stream===false?'':'checked'}> 流式显示回复（接口不兼容时取消）</label></div>`}
  c.insertAdjacentHTML('beforeend',form('all')+`<p>每个步骤都选用此模型？</p><label><input type="radio" name="same" id="yes" ${shared?'checked':''}> 是　<input type="radio" name="same" id="no" ${shared?'':'checked'}> 否，按步骤设置</label><div id="per">${enabled().map(x=>`<details ${s.current===x.id?'open':''}><summary>${esc(x.name)}</summary>${form(x.id)}</details>`).join('')}</div>`);
  for(let el of $$('[data-key]')){el.querySelector('[type=password]').value=config[el.dataset.key]?.key||'';el.insertAdjacentHTML('beforeend',contextFields(config[el.dataset.key]?.context))}
  const sync=()=>$('#per').hidden=$('#yes').checked;sync();$('#yes').onchange=$('#no').onchange=sync;
  let b=button('应用模型设置',()=>{
    const changes={};for(let el of $$('[data-key]')){let [model,key,url]=[...el.querySelectorAll('input')].map(x=>x.value.trim());changes[el.dataset.key]={model,key,url,stream:el.querySelector('[type=checkbox]').checked,context:readSettings(el)}}Object.assign(config,changes);
    online=$('#on').checked;shared=$('#yes').checked;$('#dialog').close();if($('#landing').hidden)render();else toast('模型设置已应用');
  });b.className='primary';c.append(b);
};
$('#dialog').onclose=()=>$('#content').replaceChildren();
function showRecord(){let el=$('#record');let rows=s.history.filter(x=>x.step===s.current).reverse();el.replaceChildren();if(!rows.length){el.textContent='本步骤暂无成果。生成后可在这里切换版本、打开文件。';return}
  for(const h of rows){let row=document.createElement('div');row.className='versionRow';row.innerHTML=`<span>${esc(h.model)} · ${esc(h.version)}<br><small>${esc(h.outputs.join(' · '))}</small></span>`;row.append(button('查看回复',()=>replayLive(h)),button('打开成果 ↗',()=>api('open',{version:h.version})));el.append(row)}
}
$('#history').onclick=()=>{let c=dialog('成果与修改历史',s.history.length?'':'尚未生成成果。');for(let h of [...s.history].reverse()){
  let el=document.createElement('details');el.innerHTML=`<summary>${esc(h.name)} · ${esc(h.version)} / ${esc(h.model)}</summary><pre>${esc(h.balances||'')}\n${esc(h.message)}\n${esc(h.answer)}\n${esc(h.outputs.join('\n'))}</pre>`;if(h.trace)el.append(button('查看执行记录',()=>replayLive(h)));el.append(button('打开成果 ↗',()=>api('open',{version:h.version})));c.append(el)
}};
$('#run').onclick=async()=>{
  if(running||importing)return;let cfg=activeCfg();if(online&&(!cfg?.model||!cfg.key||!cfg.url))return $('#models').onclick();
  if(online)return requestRun(cfg);
  liveStep=null;
  const saved=save(),target=s.current;running=true;liveControls();$('#run').textContent='正在本地生成…';
  try{await saved;const result=await api('run',{state:{...s,current:target},cfg,message:s.drafts?.[target]||'',passwords:keysForStep(false)});result.current=s.current;s=result;toast('已生成独立版本，可在步骤记录打开')}
  catch(e){if(e.message.includes('打开密码'))pdfKeys.clear();throw e}
  finally{running=false;render()}
};
window.addEventListener('message',async e=>{
  if(e.source!==$('#stage iframe')?.contentWindow||!(e.data instanceof Blob)||e.data.type!=='video/webm')return;
  if(s.outputKey){try{const res=await fetch('video',{method:'POST',headers:{'X-Studio':'1',Project:id,'Output-Key':s.outputKey},body:e.data});const result=await res.json();if(!result.data)throw Error(result.error);toast('录像已保存：'+result.data);return}catch{toast('写入指定目录失败，已改用浏览器下载')}}
  const a=document.createElement('a');a.href=URL.createObjectURL(e.data);a.download=s.p.title+'-视频演示.webm';a.click();setTimeout(()=>URL.revokeObjectURL(a.href),60000);
});
