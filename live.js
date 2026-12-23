'use strict';
const pageLive=$('#livePage'),reply=$('#liveReply'),liveTab=button('定位回复 ↓',()=>locateReply());
liveTab.id='liveTab';liveTab.hidden=true;$('#saved').after(liveTab);
const grants=new Set(), picturesCache=new Map(), versions=new Map();
let liveTimer,liveStep=null,following=true,requestPending=false;
const stamp=ms=>`${String(Math.floor(ms/60000)).padStart(2,'0')}:${String(Math.floor(ms/1000)%60).padStart(2,'0')}`;
function resetLive(){clearInterval(liveTimer);liveStep=null;grants.clear();versions.clear();picturesCache.clear();liveTab.hidden=true;liveTab.onclick=locateReply;reply.textContent='';pageLive.className='';$('#liveLog').open=false;$('#liveEvents').replaceChildren();$('#expandReply').textContent='展开'}
function locateReply(){if(running&&liveStep&&liveStep.id!==s.current)go(liveStep.id);pageLive.scrollIntoView({block:'nearest',behavior:'smooth'})}
function liveControls(){
  $('main').classList.toggle('viewOnly',running);
  for(const el of $$('#projects,#new,#flow,#params,#fields input,#fields textarea,#fields select,#fields button,#special input,#special textarea,#files button,#projectTemplate button,#task,#refs,#workOutput button,#prompt,#ledger,#msg,#models,#switch,#pickImages,#imageList button,#permission,#quoteReply'))el.disabled=running;
  for(const el of $$('#pinText,#memOpen,#bookOpen,#contextBar button,#staleList button'))el.disabled=running;
  if(running)$('#run').textContent=liveStep?'定位执行进度 ↓':'本地生成中…';
}
$('#run').addEventListener('click',()=>{if(running&&liveStep)locateReply()},true);
function follow(on){following=on;$('#followLive').classList.toggle('active',on);if(on)reply.scrollTop=reply.scrollHeight}
reply.onscroll=()=>{following=reply.scrollHeight-reply.scrollTop-reply.clientHeight<24;$('#followLive').classList.toggle('active',following)};
$('#followLive').onclick=()=>follow(true);
$('#topReply').onclick=()=>{follow(false);reply.scrollTop=0};
$('#expandReply').onclick=()=>{$('#expandReply').textContent=pageLive.classList.toggle('expanded')?'收起':'展开';pageLive.scrollIntoView({block:'start',behavior:'smooth'})};
$('#copyReply').onclick=async()=>{if(!reply.textContent)return toast('暂无正文');try{await navigator.clipboard.writeText(reply.textContent);toast('已复制完整回复')}catch{let range=document.createRange();range.selectNodeContents(reply);let sel=getSelection();sel.removeAllRanges();sel.addRange(range);toast(document.execCommand('copy')?'已复制完整回复':'已全选，请按 Ctrl+C')}};
$('#quoteReply').onmousedown=e=>e.preventDefault();
$('#quoteReply').onclick=()=>{const sel=getSelection();if(!sel.toString().trim()||!reply.contains(sel.anchorNode)||!reply.contains(sel.focusNode))return toast('先在回复中选中要追问的文字');const msg=$('#msg');msg.value+=(msg.value?'\n':'')+'针对「'+sel.toString().trim()+'」：';msg.oninput();msg.focus();msg.setSelectionRange(msg.value.length,msg.value.length)};
$('#msg').oninput=()=>{s.drafts??={};s.drafts[s.current]=$('#msg').value;dirty()};
$('#msg').onkeydown=e=>{if(e.ctrlKey&&e.key==='Enter'&&!e.isComposing&&!running){e.preventDefault();$('#run').click()}};
function eventLine(event){const line=document.createElement('div');line.className='event'+(event.kind==='output'?' output':'');line.innerHTML=`<time>${stamp(event.ms)}</time><span>${esc(event.value)}</span>`;$('#liveEvents').append(line);$('#liveCount').textContent=$('#liveEvents').childElementCount+' 条'}
function renderInline(){
  if(!s||!current())return;
  $('#msg').value=s.drafts?.[s.current]||'';$('#msg').placeholder='输入约束，可粘贴或拖入参考图。Ctrl+Enter 提交';paintPictures();
  const live=liveStep?.id===s.current?liveStep:null;
  const latest=s.history.findLast(v=>v.step===s.current),h=versions.get(s.current)||latest;
  const text=live?live.text:(h?.answer||'');
  pageLive.classList.toggle('hasReply',!!text||!!live);pageLive.classList.toggle('pending',!!live&&running);pageLive.classList.toggle('failed',!!live?.error);
  $('#replyLabel').textContent=!live&&h?.model==='本地模板'?'本步输出':'模型回复';
  $('#liveModel').textContent=live?.model||h?.model||'';
  $('#liveState').textContent=live?live.status:h?`${h===latest?'最新版本':'历史版本'} · ${h.version}`:'等待生成';
  $('#liveClock').textContent=live?stamp(live.elapsed):'';
  reply.textContent=text;reply.dataset.empty=live?'正在等待模型返回正文…':'本步生成的完整文字将显示在这里。可用滚轮浏览，也可拖动右下角调整高度。';
  $('#liveChars').textContent=text.length+' 字符';$('#liveFinal').hidden=!live?.error;$('#liveFinal').textContent=live?.error||'';
  $('#liveEvents').replaceChildren();$('#liveCount').textContent='0 条';for(const item of (live?live.events:h?.trace||[]))eventLine(item);
  liveTab.hidden=false;liveTab.textContent=running&&liveStep?'执行中 · '+liveStep.name:'定位回复 ↓';
  reply.scrollTop=0;follow(!!live&&running);
}
function replayLive(h){if(running)return toast('请等待当前任务结束');if(!s.steps.some(t=>t.id===h.step&&t.enabled))return toast('该步骤已移除或停用，全文请在历史中查看');$('#dialog').close();liveStep=null;versions.set(h.step,h);if(s.current!==h.step)go(h.step);else renderInline();locateReply()}
function pushLive(event){
  const job=liveStep,visible=job.id===s.current;
  if(event.kind==='delta'){
    job.text+=event.value;if(!visible)return;
    reply.append(document.createTextNode(event.value));$('#liveChars').textContent=job.text.length+' 字符';
    if(following)reply.scrollTop=reply.scrollHeight;
  }else{
    job.events.push(event);if(event.kind==='stage')job.status=event.value;
    if(visible){eventLine(event);$('#liveState').textContent=job.status}
  }
}
async function runLive(cfg,passwords,approval){
  const step=current(),message=$('#msg').value,started=performance.now(),snapshot=structuredClone(s);
  const saved=save();running=true;versions.delete(step.id);liveTab.onclick=locateReply;$('#toast').hidden=true;
  const job=liveStep={id:step.id,name:step.name,status:'正在准备任务',events:[],text:'',model:cfg.model,elapsed:0};
  renderInline();liveControls();locateReply();
  liveTimer=setInterval(()=>{job.elapsed=performance.now()-started;if(job.id===s.current)$('#liveClock').textContent=stamp(job.elapsed)},500);
  try{
    await saved;
    const response=await fetch('live',{method:'POST',headers:{'X-Studio':'1','Content-Type':'application/json'},body:JSON.stringify({id,state:snapshot,cfg,message,passwords,approval})});
    if(!response.ok||!response.body)throw Error('本地服务没有响应');
    const reader=response.body.pipeThrough(new TextDecoderStream()).getReader();let buffer='',result;
    for(;;){const {value,done}=await reader.read();if(done)break;buffer+=value;
      let end;while((end=buffer.indexOf('\n'))>=0){const event=JSON.parse(buffer.slice(0,end));buffer=buffer.slice(end+1);
        if(event.kind==='error')throw Error(event.value);
        if(event.kind==='result')result=event.value;else pushLive(event);
      }
    }
    if(!result)throw Error('连接提前中断，请检查历史版本后再决定是否重试。');
    result.current=s.current;s=result;const h=s.history.at(-1);job.status='执行完成 · '+h.outputs.length+' 个文件';
    if(!job.text||step.id==='design'&&s.p.kind!=='custom')job.text=h.answer;
  }catch(e){if(e.message.includes('打开密码'))pdfKeys.clear();job.error=e.message;job.status='执行失败 · 未自动重试'}
  finally{
    running=false;clearInterval(liveTimer);job.elapsed=performance.now()-started;
    const position=reply.scrollTop,auto=following;render();
    if(job.id===s.current){if(!auto)reply.scrollTop=position;else follow(true)}
    else{liveTab.textContent=job.name+' · '+job.status;liveTab.onclick=()=>{go(job.id);locateReply();liveTab.onclick=locateReply};toast(job.status)}
  }
}
function paintPictures(){
  let list=$('#imageList');list.replaceChildren();const sid=s.current,project=id;
  for(const [index,pic] of (s.pictures?.[sid]||[]).entries()){
    const box=document.createElement('div'),img=new Image();img.alt=pic.name;img.title='点击放大 · '+pic.name;
    const remove=button('×',()=>{if(running)return;s.pictures[sid].splice(index,1);paintPictures();save()});remove.title='从本步骤移除';
    box.append(img,remove,Object.assign(document.createElement('span'),{textContent:'图 '+(index+1)}));list.append(box);
    const load=async()=>{const url=picturesCache.get(pic.id)||await api('picturePreview',{uid:pic.id});if(project!==id||!box.isConnected)return;picturesCache.set(pic.id,url);img.src=url;
      img.onclick=()=>{const panel=dialog('约束图 '+(index+1)+' · '+pic.name,'');const full=new Image();full.src=url;full.style.width='100%';panel.append(full)};
    };load().catch(()=>{img.alt='图片丢失，请移除'})
  }
}
async function addPictures(files){
  if(!files.length||!startImport())return;const sid=s.current,pid=id;s.pictures??={};const rows=s.pictures[sid]??=[];
  try{if(rows.length+files.length>6)throw Error('每步最多 6 张图片');for(const file of files){if(file.size>12*1024**2)throw Error('单张图片不能超过 12 MB');const pic=await api('picture',{},file);if(pid!==id)return;rows.push(pic);await save()}toast('已添加本步图片，在线执行时提交给视觉模型')}
  finally{endImport();paintPictures()}
}
$('#pickImages').onclick=()=>$('#imageInput').click();$('#imageInput').onchange=e=>{const files=[...e.target.files];e.target.value='';addPictures(files)};
dropOn($('#composer'),addPictures);
$('#msg').onpaste=e=>{const pics=[...e.clipboardData.files].filter(f=>f.type.startsWith('image/'));if(pics.length){e.preventDefault();addPictures(pics)}};
function endpointFor(t){return config[shared?'all':t.id]?.url?.trim()}
function permissionPanel(info,steps,cfg,run){
  return new Promise(resolve=>{
    const panel=dialog('开始前确认 · 本项目权限',`<p><b>${esc(s.p.title)}</b>　·　${esc(cfg.model)}<br>${esc(cfg.url)}</p><p>允许按以下步骤读取项目资料、发送给此接口并写入成果。包括参数、指令、预算汇总、全局及相关步骤记忆、按相关性选取的项目历史和下列资料。附件可能额外计费。</p><div id="consentRows"></div><p>写入位置（已检查可写）：<br>${esc(info.output)}</p><small>仅本次打开有效；新增记忆、图片、技能或变更资料范围后重新核对。索引不自动外发。</small><div class="approveActions"><button id="denyAccess">取消</button><button id="allowAccess" class="primary">${run?'确认并开始':'确认此范围'}</button></div>`);
    for(const t of steps){const parts=[];for(const f of s.files){const pick=f.byStep?.[t.id]||f;if(pick.mode==='off')continue;parts.push(`${f.name} · ${readModes[pick.mode||'text']}${f.pages&&pick.mode!=='file'?' '+pick.span+' 页':''}`)}
      for(const row of s.pictures?.[t.id]||[])parts.push('约束图：'+row.name);
      const selected=config[shared?'all':t.id];const el=document.createElement('div');el.innerHTML=`<b>${esc(t.name)} · ${esc(selected?.model||'未配置')}</b><br><small>${esc([...parts,...t.skills].join(' / ')||'无额外附件')}</small>`;$('#consentRows').append(el)
    }
    let accepted=false;$('#dialog').addEventListener('close',()=>resolve(accepted),{once:true});
    $('#allowAccess').onclick=()=>{accepted=true;for(const key of Object.values(info.scopes))grants.add(key);$('#dialog').close()};
    $('#denyAccess').onclick=()=>$('#dialog').close();
  })
}
async function requestRun(cfg,run=true){
  if(requestPending||running||importing)return;
  requestPending=true;
  try{
    if(!s.p.title.trim())return toast('请先填写课题名称');
    if(run&&s.current==='drawing'&&s.p.kind!=='custom'&&!s.p.drawings.length)return toast('请勾选需要的图纸');
    const sid=s.current,pid=id,endpoint=cfg.url.trim(),steps=enabled().filter(t=>endpointFor(t)===endpoint);
    const plan=await contextCheck(true);if(plan.blocked){contextDetails(plan);return}
    const info=await api('preflight',{state:s,endpoint,steps:steps.map(t=>t.id)});
    if(pid!==id||sid!==s.current||cfg!==activeCfg()||!online)return;
    const token=info.scopes[sid];
    if(!run||!grants.has(token)){
      if(!await permissionPanel(info,steps,cfg,run))return;
    }
    if(run)await runLive(cfg,keysForStep(true),token);else toast('已确认本项目和当前接口的资料范围');
  }finally{requestPending=false}
}
$('#permission').onclick=()=>{
  const cfg=activeCfg();const panel=dialog('项目授权管理',`<p>${online?'当前模型地址：'+esc(cfg?.url||'未配置'):'当前为离线模式，不向模型发送资料。'}<br>本次已确认 ${grants.size} 个步骤范围。重新打开项目后自动失效。</p>`);
  panel.append(button('撤销全部授权',()=>{grants.clear();$('#dialog').close();toast('下次调用前将重新确认')}));
  if(cfg?.model&&cfg?.key&&cfg?.url)panel.append(button('检查并确认权限',()=>{$('#dialog').close();setTimeout(()=>requestRun(cfg,false),50)}))
};
