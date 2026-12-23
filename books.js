'use strict';

(() => {
  const hints = {
    design:'机构 方案 传动 自由度', route:'传动比 运动副 运动简图 自由度',
    report:'选型 强度 校核 转矩 功率 寿命', cad:'装配 基准 零件', drawing:'公差 配合 粗糙度 尺寸',
    film:'装配 运动 传动', slides:'设计方案 验证 结论', control:'控制 电机 传感器 互锁',
    reliability:'失效 寿命 可靠性', validation:'试验 测量 误差', compare:'方案 对比 优缺点'
  };
  function suggest(step) {
    const replyText=typeof document!=='undefined'?document.querySelector('#liveReply')?.textContent||'':'';
    const extra=replyText.match(/建议查找[：:]\s*([^\n]{1,90})/)?.[1]||'';
    const text = [extra,$('#msg')?.value, step.name, step.prompt, step.criteria].join(' ');
    const known = /接触疲劳|弯曲疲劳|齿面|齿根|齿轮|蜗杆|蜗轮|带传动|链传动|减速器|滚动轴承|轴承|轴径|联轴器|键连接|螺纹|螺栓|润滑|密封|电动机|电机|传动比|模数|扭矩|转矩|强度|校核|载荷|寿命|效率|曲柄|滑块|凸轮|连杆|自由度|公差|配合|传感器|[A-Za-z]+[\w.-]*/g;
    const words = [...(text.match(known)||[]), ...(hints[step.id]||step.name).split(/\s+/)];
    return [...new Set([...extra.split(/[\s，、,；。]+/).filter(Boolean),...words])].slice(0,14).join(' ');
  }

  window.openBooks = async function openBooks() {
    if (!s || !$('#landing').hidden || running || importing) return toast('请在项目工作区空闲时打开教材检索');
    const project = s, step = current(), files = s.files.filter(f=>f.original && f.pages);
    if (!files.length) return dialog('教材检索','<p>请先导入 PDF 原件。旧版项目只有文字缓存时，需重新导入 PDF。</p>');
    dialog(`教材检索 · ${step.name}`, `<style>
      #dialog:has(#bk){width:min(950px,95vw)}
      #bk{display:grid;gap:12px;overflow-wrap:anywhere;line-height:1.55}
      #bk .bk-row{display:flex;align-items:center;gap:7px;flex-wrap:wrap}
      #bk label,#bk input,#bk select,#bk textarea{margin:0;min-width:0}
      #bk .grow{flex:1;min-width:135px;width:auto} #bk button{padding:6px 10px}
      #bk .bk-page{width:75px} #bk label{display:inline-flex;align-items:center;gap:4px;cursor:pointer}
      #bk input[type=checkbox]{width:auto;accent-color:var(--green)}
      #bk label:has(:checked){font-weight:700;color:var(--green)}
      #bk .bk-entry{padding:10px 0;border-bottom:1px solid var(--line)}
      #bk .bk-entry:first-child{padding-top:0} #bk .bk-entry span{color:var(--dim);font-size:13px;display:block;margin:5px 0}
      #bk .bk-columns{display:grid;grid-template-columns:minmax(0,1.2fr) minmax(0,1fr);gap:16px}
      #bk .bk-pane{min-height:190px;max-height:45vh;overflow:auto;padding:12px;background:var(--paper);border-top:2px solid var(--green)}
      #bk img{width:100%;margin-top:10px} #bk textarea{width:100%;resize:vertical}
      #bk .bk-pane small{display:block;margin:5px 0} #bk .bk-pick{font:600 13px Consolas,'Microsoft YaHei UI',monospace;color:var(--green)}
      @media(max-width:700px){#bk .bk-columns{grid-template-columns:1fr}}
    </style><div id="bk">
      <small>仅在本机检索。文字、目录、标注和 OCR 会明文保存在项目索引中，包括加密 PDF 的内容。页码按 PDF 顺序，从 1 开始。</small>
      <div class="bk-row"><select class="grow" aria-label="教材" id="bk-file">${files.map(f=>`<option value="${esc(f.id)}">${esc(f.name)} · ${f.pages} 页</option>`).join('')}</select>
        <button id="bk-index">建立索引</button><button id="bk-clear">删除索引</button></div>
      <small id="bk-status" role="status"></small>
      <div class="bk-row"><input id="bk-q" class="grow" aria-label="检索词" maxlength="512" placeholder="空格分隔，多词命中优先" value="${esc(suggest(step))}">
        <button id="bk-suggest">按本步指令</button><label><input type="checkbox" id="bk-all" checked>全部教材</label><button id="bk-find" class="primary">检索</button></div>
      <div class="bk-columns"><div id="bk-results" class="bk-pane"></div>
        <div id="bk-view" class="bk-pane"><div class="bk-row">PDF 页<input class="bk-page" aria-label="预览页码" id="bk-page" type="number" min="1" value="1"><button id="bk-preview">预览与标注</button></div>
          <div id="bk-detail"><small>扫描页没有文字层时，可按页预览并手动标注关键词。</small></div>
        </div></div>
      <div class="bk-row"><span class="bk-pick grow" id="bk-count"></span><button id="bk-reset">清空勾选</button><button id="bk-apply" class="primary">应用到本步</button></div>
      <small>只替换已勾选教材在本步的读取设置，改为视觉读图。其余附件保持原设置。应用不会调用模型。</small>
    </div>`);
    const panel = $('#bk'), el = key=>panel.querySelector('#bk-'+key),
          file = ()=>files.find(f=>f.id===el('file').value), selected = new Set();
    let status, hits = [], busy = false;
    const active = ()=>panel.isConnected && $('#dialog').open && project===s && s.current===step.id;
    const run = async fn=>{
      if (!active() || busy) return;
      busy = true;panel.inert = true;
      try { await fn() }
      catch (e) { if (active()) toast(e.message) }
      finally { busy = false; panel.inert = false }
    };
    const click = (key, fn)=>el(key).onclick = ()=>run(fn);
    const request = (op, args={})=>api('books',{op,uid:file().id,...args});
    function summary() {
      const f=file(), info=status.stats[f.id];
      el('status').textContent = info.missing?'原件已丢失，请重新导入。':!info.indexed?'本书未建立索引。请先建立索引，再检索或标注。':
        `${info.pages} 页 · 文字层 ${info.text} 页 · 目录定位 ${info.toc} 页 · 标注 ${info.notes} 页 · OCR ${info.ocr} 页`;
      el('index').disabled=info.missing;el('index').textContent=info.indexed?'重建索引':'建立索引';
      el('clear').disabled=!info.pages;el('preview').disabled=info.missing;el('page').max=f.pages;
    }
    async function refresh(){ status=await request('status');summary() }
    function selectionMap(){
      const value={};
      for(const key of selected){const [uid,page]=key.split(':');(value[uid]??=[]).push(+page)}
      return value;
    }
    function sync(){
      for(const box of panel.querySelectorAll('[data-pick]'))box.checked=selected.has(box.dataset.pick);
      const map=selectionMap();
      el('count').textContent=`已勾选 ${selected.size} 页　`+files.filter(f=>map[f.id]).map(f=>`${f.name}：${map[f.id].sort((a,b)=>a-b).join(',')}`).join('；');
      el('apply').disabled=!selected.size || selected.size>16;
    }
    function choices(f,n){
      return [n-1,n,n+1].filter(i=>i>0&&i<=f.pages).map(i=>`<label><input type="checkbox" data-pick="${esc(f.id)}:${i}">${i===n?'本页 ':i<n?'前页 ':'后页 '}${i}</label>`).join('');
    }
    panel.onchange=e=>{const k=e.target.dataset.pick;if(k){e.target.checked?selected.add(k):selected.delete(k);sync()}};
    function resetView(){el('page').value=1;el('detail').replaceChildren();summary()}
    async function search(){
      if(!active())return;
      const query=el('q').value.trim(), all=el('all').checked;
      hits=query?await request('search',{query,uid:all?'':file().id}):[];
      const count=files.filter(f=>(all||f===file())&&status.stats[f.id].indexed).length;
      const results=el('results');
      results.innerHTML=!count?'尚无可用索引。选择教材并建立索引后即可检索。':!query?'请输入检索词。':!hits.length?
        `已检索 ${count} 份教材，未命中。可缩短关键词，或预览扫描页添加标注。`:
        `<div class="bk-row"><small class="grow">${count} 份教材 · 按相关度显示前 ${hits.length} 页</small><button id="bk-top">勾选前 ${Math.min(hits.length,3)} 页</button></div>`+
        hits.map((h,i)=>{
          const f=files.find(f=>f.id===h.uid);
          return `<div class="bk-entry"><b>${esc(f.name)} · P${h.page}</b><small>${esc(h.sources.join(' / '))} · 相关分 ${h.score}</small>
            <span>${esc(h.snippet)}</span><div class="bk-row">${choices(f,h.page)}<button data-hit="${i}">查看</button></div></div>`;
        }).join('');
      if(hits.length)click('top',()=>{for(const h of hits.slice(0,3))selected.add(`${h.uid}:${h.page}`);sync()});
      results.scrollTop=0;sync();
    }
    async function preview(){
      const f=file(), n=+el('page').value;
      if(!Number.isInteger(n)||n<1||n>f.pages)throw Error(`页码应为 1 至 ${f.pages} 的整数`);
      let img;
      try{img=await api('pagePreview',{file:f,page:n,password:unlock(f)})}
      catch(e){if(f.locked)pdfKeys.delete(f.id);throw e}
      if(!active())return;
      const data=status.stats[f.id].indexed?await request('page',{page:n}):null;
      el('detail').innerHTML=`<small>${esc(f.name)} · PDF 第 ${n} 页 ${esc(data?.toc)}</small><div class="bk-row">${choices(f,n)}</div>`+
        (data?`<textarea id="bk-note" rows="2" maxlength="2000" aria-label="页标注" placeholder="输入关键词或笔记，保存后可检索">${esc(data.note)}</textarea>
          <div class="bk-row"><button id="bk-store">保存标注</button>${status.language?`<button id="bk-ocr">本页 OCR</button><small>${esc(status.language)}</small>`:'<small>本机无可用 Tesseract 语言包或程序</small>'}</div><small id="bk-output">${esc(data.ocr)}</small>`:'<small>建立索引后可标注</small>')+
        `<img alt="PDF 第 ${n} 页预览">`;
      el('detail').querySelector('img').src=img;el('view').scrollTop=0;sync();
      if(data){
        click('store',async()=>{
          await request('note',{uid:f.id,page:n,note:el('note').value});
          if(active()){await refresh();await search();toast('页标注已保存至本机')}
        });
        if(status.language)click('ocr',async()=>{
          el('output').textContent='本机正在识别…';
          try{const result=await request('ocr',{uid:f.id,page:n,password:unlock(f)});el('output').textContent=result.ocr}
          catch(e){el('output').textContent=data.ocr;throw e}
          if(active()){await refresh();await search()}
        });
      }
    }
    el('results').onclick=e=>{
      const h=hits[e.target.dataset.hit];if(!h)return;
      run(async()=>{el('file').value=h.uid;resetView();el('page').value=h.page;await preview()});
    };
    el('file').onchange=()=>run(()=>{resetView();return search()});
    el('all').onchange=()=>run(search);
    el('q').onkeydown=e=>{if(e.key==='Enter'&&!e.isComposing)run(search)};
    click('find',search);click('preview',preview);click('reset',()=>{selected.clear();sync()});
    click('suggest',()=>{el('q').value=suggest(step);return search()});
    click('index',async()=>{
      const f=file();
      if(f.locked&&!confirm('此加密文件的文字、目录和标注将以明文保存在本机项目索引。继续？'))return;
      el('status').textContent='正在本机提取 PDF 文字与目录…';
      try{await request('index',{password:unlock(f)})}
      catch(e){if(f.locked)pdfKeys.delete(f.id);summary();throw e}
      if(active()){await refresh();resetView();await search()}
    });
    click('clear',async()=>{
      if(!confirm(`删除《${file().name}》的本地索引、OCR 与手动标注？不删除原件。`))return;
      await request('clear');if(active()){await refresh();resetView();await search()}
    });
    click('apply',async()=>{
      const changes=await request('selection',{step:step.id,selected:selectionMap()});
      if(!active())return;
      const before=new Map();
      for(const f of files)if(changes[f.id]){
        before.set(f,f.byStep);f.byStep={...f.byStep,[step.id]:changes[f.id]};
      }
      try{await save()}catch(e){for(const [f,old] of before)f.byStep=old;throw e}
      if(active()){$('#dialog').close();showFiles();toast(`已将 ${selected.size} 页应用到「${step.name}」，未调用模型`)}
    });
    await run(async()=>{await save();if(active()){await refresh();await search()}});
  };
})();
