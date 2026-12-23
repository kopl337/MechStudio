// Project-local notes and parameter checkpoints. No file or model calls here.
(() => {
  'use strict';
  const categories = ['核心要求','设计决策','否决方案','待解决','已解决','参数'];
  const fields = p => Object.keys(labels).filter(k => Number.isFinite(p[k]));
  const scope = key => key ? (s.steps.find(t => t.id === key)?.name || '已移除步骤') + ' · ' + key : '全局';
  const affected = ids => s.steps.filter(t => ids.includes(t.id)).map(t => t.name).join('、');
  const diff = (before, after) => fields(before).filter(k => before[k] !== after[k]);
  const snapshot = p => Object.fromEntries(fields(p).map(k => [k,p[k]]));
  function memory() {
    const m = s.memory ??= {};
    m.items ??= [];
    m.locks ??= [];
    m.revisions ??= [];
    return m;
  }

  // Call before assigning s.p. The caller owns saving/rendering the whole change.
  window.markChanges = async (before, after, reason='手动修改前') => {
    const project = s, m = memory();
    const locked = m.locks.filter(k => before[k] !== after[k]);
    if (locked.length) throw Error('请先在工程记忆中解锁：' + locked.map(k => labels[k] || k).join('、'));
    const ids = await api('impact', {before,after,steps:s.steps});
    if (s !== project) throw Error('项目已切换，请重新操作');
    if (diff(before,after).length) {
      m.revisions.push({version:new Date().toLocaleString(),name:reason,params:snapshot(before)});
    }
    s.stale = [...new Set([...(s.stale || []), ...ids])];
    if (ids.length) toast('建议重新生成：' + affected(ids));
    return ids;
  };

  // Only explicit named assignments share a logical key. A general note can
  // contain many colons/newlines and should never silently replace another.
  function assignment(item) {
    return item.kind === '参数' && item.text.match(/^([^=：:\n]+)[=：:]/)?.[1].trim().toLowerCase();
  }

  window.openMemory = (selected='') => {
    if (running) return toast('请等待生成完成后再编辑工程记忆');
    const m = memory(), project = s;
    const seed = typeof selected === 'string' ? selected.trim() : '';
    const content = dialog('工程记忆', `<style>
      #mem .tools{display:flex;align-items:center;gap:7px;flex-wrap:wrap}
      #mem .tools>*{margin:0} #mem .tools>label{flex:1;min-width:125px}
      #mem .tools :is(input,select){width:100%} #mem textarea{width:100%;min-height:74px}
      #mem button{padding:6px 10px} #mem button[aria-pressed=true]{background:var(--ink);color:white}
      #mem .note{border-top:1px solid var(--line);padding:12px 0;overflow-wrap:anywhere}
      #mem .copy{white-space:pre-wrap;margin:6px 0;line-height:1.65}
      #mem .warn{border-left:3px solid var(--warm);padding:7px 10px;background:var(--paper)}
      #mem table{width:100%;text-align:left;border-collapse:collapse;font-variant-numeric:tabular-nums}
      #mem :is(td,th){padding:6px 4px;border-bottom:1px solid var(--line)}
      #mem td:last-child{text-align:right} #mem strong{color:var(--green)}
      #mem summary{overflow-wrap:anywhere} #mem details{margin-top:12px}
    </style><div id="mem"><div class="tools" id="memTabs"></div><div id="memAlert"></div><div id="memBody"></div></div>`);
    const root = content.querySelector('#mem'), body = $('#memBody');
    let busy = false;
    const tabs = ['记忆条目','工程参数','版本回退'];
    function action(title, fn, parent, primary=false) {
      const b = button(title, async () => {
        if (busy || running || project !== s) return;
        busy = true;
        try { await fn(); } catch (e) { toast(e.message); } finally { busy = false; }
      });
      if (primary) b.className = 'primary';
      parent.append(b);
      return b;
    }
    function show(index=0) {
      if (!root.isConnected) return;
      const bar = $('#memTabs');
      bar.replaceChildren();
      tabs.forEach((title,i) => action(title, () => show(i), bar).setAttribute('aria-pressed',i===index));
      const stale = affected(s.stale || []);
      $('#memAlert').innerHTML = stale ? `<p class="warn">建议重新生成：${esc(stale)}</p>` : '';
      body.replaceChildren();
      [notes, parameters, versions][index]();
    }
    async function commit(index) {
      render();
      show(index);
      await save();
    }
    function notes() {
      const tools = document.createElement('p');
      body.append(tools);
      action('＋ 新增记忆', () => editNote({}), tools, true);
      tools.append(`　${m.items.length} 条 · ${m.items.filter(x => x.kind==='待解决').length} 条待解决`);
      if (!m.items.length) tools.append('。可记录全局要求或仅用于特定步骤的决策。');
      for (const item of [...m.items].reverse()) {
        const row = noteRow(item,body);
        action(item.locked?'解锁':'锁定', () => { item.locked=!item.locked; return commit(0); }, row);
        if (item.locked) continue;
        action('编辑', () => editNote(item,item), row);
        if (item.kind==='待解决') action('标为已解决', () => { item.kind='已解决'; return commit(0); }, row);
        action('删除', () => {
          if (!confirm('删除这条记忆？历史版本中的记录不变。')) return;
          m.items.splice(m.items.indexOf(item),1);
          return commit(0);
        }, row);
      }
    }
    function noteRow(item,parent) {
      const row = document.createElement('div');
      row.className = 'note';
      row.innerHTML = `<strong>${esc(item.kind)}</strong> <small>${esc(scope(item.step))} · ${esc(item.source || '手动录入')}${item.locked?' · 已锁定':''}</small><div class="copy">${esc(item.text)}</div><div class="tools"></div>`;
      parent.append(row);
      return row.lastElementChild;
    }
    function editNote(seed, original=null, fromHistory=false) {
      $('#memTabs').replaceChildren();
      const scopes = [...new Set(['',...s.steps.map(t => t.id),seed.step || ''])];
      body.innerHTML = `<div class="tools">
        <label>类别<select id="memKind">${option(Object.fromEntries(categories.map(k=>[k,k])),seed.kind)}</select></label>
        <label>适用范围<select id="memStep">${option(Object.fromEntries(scopes.map(k=>[k,scope(k)])),seed.step || '')}</select></label>
        <label>来源<input id="memSource" value="${esc(seed.source || '手动录入')}"></label></div>
        <label>内容<textarea id="memText" rows="4" placeholder="参数备注请写成 名称=数值及单位">${esc(seed.text)}</textarea></label>
        <p>参数备注不修改计算值。要防止实际数值变更，请在「工程参数」中锁定。</p><div class="tools"></div>`;
      const tools = body.lastElementChild;
      action(fromHistory?'确认恢复':'保存记忆', () => {
        const next = {id:original?.id || uid(),kind:$('#memKind').value,step:$('#memStep').value,
          text:$('#memText').value.trim(),source:$('#memSource').value.trim() || '手动录入',locked:!!seed.locked};
        if (!next.text) throw Error('请输入记忆内容');
        const peers = m.items.filter(x => x!==original && x.step===next.step && x.kind===next.kind);
        if (peers.some(x => x.text===next.text)) throw Error('该范围已有相同记忆');
        const name = assignment(next);
        const clash = name && peers.find(x => assignment(x)===name);
        if (clash && (original || clash.locked)) throw Error('同名参数已存在，请先处理原条目：'+clash.text);
        const target = original || clash;
        if (target?.locked) throw Error('请先解锁原记忆');
        if ((clash || fromHistory) && !confirm(`${target?'替换：'+target.text:'新增记忆'}\n→ ${next.text}\n确定继续？`)) return;
        if (target) Object.assign(target,next,{id:target.id});
        else m.items.push(next);
        return commit(0);
      },tools,true);
      action('取消', () => show(fromHistory?2:0),tools);
      $('#memText').focus();
    }
    function parameters() {
      if (!fields(s.p).length) {
        body.innerHTML = '<p>当前建模方式没有工程数值。可在「记忆条目」中记录参数备注，或切换到参数化机构。</p>';
        return;
      }
      body.innerHTML = '<p>锁定后，手动修改、生成和版本回退都不能改变该值。</p><table><thead><tr><th>工程参数</th><th>当前值</th><th></th></tr></thead><tbody></tbody></table>';
      const table = body.querySelector('tbody');
      for (const k of fields(s.p)) {
        const row = table.insertRow(), locked = m.locks.includes(k);
        row.insertCell().textContent = labels[k];
        row.insertCell().textContent = s.p[k];
        action(locked?'解锁':'锁定', () => {
          m.locks = locked ? m.locks.filter(x => x!==k) : [...m.locks,k];
          return commit(1);
        },row.insertCell(),locked);
      }
    }
    function versions() {
      body.innerHTML = '<p>展开比较当前值与历史值。回退仅修改表中参数，保留历史成果、现有记忆和锁定设置。修改前会保留快照。</p>';
      const entries = [...m.revisions].reverse().concat([...s.history].reverse().filter(h => h.params || h.memorySnapshot));
      if (!entries.length) body.append('暂无快照。修改参数或生成新版本后可在此查看。');
      for (const h of entries) {
        const details = document.createElement('details');
        const available = fields(h.params || {}).filter(k => Number.isFinite(s.p[k]));
        const target = {...s.p};
        for (const key of available) target[key] = h.params[key];
        const changed = diff(s.p,target);
        const title = `${h.name || h.step} · ${h.version}`;
        details.innerHTML = `<summary>${esc(title)} · ${changed.length} 项差异</summary>`;
        body.append(details);
        details.ontoggle = () => {
          if (!details.open || details.children.length>1) return;
          const table = document.createElement('table');
          if (available.length) details.append(table);
          else details.append('当前建模方式下无可恢复的工程数值。');
          table.innerHTML = '<tr><th>参数</th><th>当前</th><th>历史</th><th></th></tr>';
          for (const key of available) {
            const row = table.insertRow();
            for (const val of [labels[key],s.p[key],target[key]]) row.insertCell().textContent=val;
            const cell = row.insertCell();
            if (!changed.includes(key)) continue;
            if (m.locks.includes(key)) cell.textContent='已锁定';
            else action('恢复此项', () => restore({...s.p,[key]:target[key]},title), cell);
          }
          if (changed.length) action('回退全部参数', () => restore(target,title),details,true);
          const items = Array.isArray(h.memorySnapshot) ? h.memorySnapshot : h.memorySnapshot?.items;
          for (const item of items || []) {
            const row = noteRow(item,details), now = m.items.find(x => x.id===item.id);
            if (now?.locked) row.append('当前记忆已锁定');
            else action('恢复记忆…', () => editNote({...item,source:`${item.source || '历史记忆'} · ${h.version}`},now,true),row);
          }
        };
      }
    }
    async function restore(after,title) {
      const before = s.p, keys = diff(before,after);
      const locked = keys.filter(k => m.locks.includes(k));
      if (locked.length) throw Error('请先解锁：'+locked.map(k => labels[k]).join('、'));
      const changes = keys.map(k => `${labels[k]}：${before[k]} → ${after[k]}`).join('\n');
      if (!confirm(`回退至 ${title}？\n${changes}\n历史成果不变。`)) return;
      await api('preview',{state:{p:after,current:'report'}});
      if (s!==project || s.p!==before || !root.isConnected) return;
      await window.markChanges(before,after,'版本回退前');
      s.p = after;
      await commit(2);
    }
    if (seed) editNote({text:seed,source:scope(s.current)+' · 选中文字',step:s.current});
    else show();
  };
})();
