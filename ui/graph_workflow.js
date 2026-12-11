'use strict';
const GW_MOTIF='graph-author';
const GW={wordPage:0,wordProject:'',reviewJob:''};
function gwItem(){return state.p?.mode==='fiction'?'story':'article';}
function gwSteps(active){
 return `<ol class="gw-steps" aria-label="Writing steps">${['Find angles','Choose an angle','Review outline','Write & export'].map((s,i)=>`<li ${i===active?'aria-current="step"':''}><span>${i+1}</span>${s}</li>`).join('')}</ol>`;
}
function gwMaterial(){
 const p=state.p,m=GM.model,b=p.article_material||{};
 const excluded=new Set(p.brief.excluded_nodes);
 const nodeIds=(b.node_ids||[]).filter(id=>m.nodes[id]&&!excluded.has(id));
 const sourceIds=(b.source_ids||[]).filter(id=>m.sourceById[id]?.enabled&&m.sourceById[id].role!=='voice');
 return {nodeIds,sourceIds};
}
function gwScope(kind,id){
 const scope=GraphMap.writingScope(GM.model,kind,id,state.p.brief.excluded_nodes);
 if(!scope)return null;
 return kind==='source'?{nodes:[],sources:[id]}:{nodes:scope.nodeIds,sources:[]};
}
function gwUse(kind,id){
 if(state.p.mode==='science')return '';
 const scope=gwScope(kind,id);
 if(!scope)return '';
 const m=gwMaterial(),chosen=scope.nodes.every(i=>m.nodeIds.includes(i))&&scope.sources.every(i=>m.sourceIds.includes(i));
 const what=kind==='group'?`${fmt(scope.nodes.length)} notes`:kind==='source'?'source':'note';
 return btn(`${chosen?'Remove':'Add'} ${what} ${chosen?'from':'to'} ${gwItem()}`,'gw-use',chosen?'check':'plus','small',`aria-pressed="${chosen}" data-kind="${kind}" data-id="${esc(id)}" ${busy()?'disabled':''}`);
}
function gwPanel(){
 const p=state.p;
 if(p.mode==='science')return `<section class="gw-panel"><div><h2>Write a research manuscript</h2><p>Screen and appraise your sources at the Research desk, then outline your manuscript.</p></div>${btn('Open Research desk','science-home','arrow','small')}</section>`;
 const noun=gwItem(),m=gwMaterial(),a=selectedAngle(),hasGraph=GM.model.counts.nodes>0;
 const count=m.nodeIds.length+m.sourceIds.length;
 return `<section id="gw-start" class="gw-panel" aria-label="Write from the graph"><div><h2>Write ${noun==='article'?'an article':'a story'} from this graph</h2>${gwSteps(0)}</div>
 <div class="gw-actions">${btn('Find '+noun+' angles','gw-find','spark','primary',busy()||!hasGraph?'disabled':'')}
 ${p.angles.length?btn(a?'Continue with this angle':'See saved angles','tab','arrow','small','data-tab="angles"'):''}</div>
 <div class="gw-strip"><p>GraphPaper looks for agreements, conflicts and chains of ideas across your graph. Choose a suggested angle to see which notes and sources it uses.</p>
 <div class="gw-actions">${btn(`Material for this ${noun} (${count})`,'gw-material','list','small ghost')}${btn(p.article_material.question?'Edit search question':'Add a search question','gw-question','pen','small ghost')}${btn('Use my own angle','gw-own','','small ghost')}</div></div></section>`;
}
function gwWordingButton(node){
 return ['source','document','article','paper','reference','section','manuscript','unresolved_reference'].includes(node.kind)?'':
  btn('Improve this note','gw-word-one','pen','small ghost',`data-id="${esc(node.id)}" ${busy()?'disabled':''}`);
}
function gwReviewMaterial(){
 gmEnsure();
 const m=gwMaterial(),noun=gwItem(),model=GM.model;
 const rows=(kind,ids)=>ids.map(id=>`<li><span>${esc(kind==='node'?model.nodes[id].label:model.sourceById[id].title)}</span>${btn('Remove','gw-remove','x','small ghost',`data-kind="${kind}" data-id="${esc(id)}" ${busy()?'disabled':''}`)}</li>`).join('');
 showModal(`Material for this ${noun}`,'You can add notes from several branches and whole sources. GraphPaper also searches connections across the rest of the graph.',
 `<div class="gw-material-list"><h3>Notes (${m.nodeIds.length})</h3>${m.nodeIds.length?`<ul>${rows('node',m.nodeIds)}</ul>`:'<p>Open a note or group and choose Add to article.</p>'}
 <h3>Sources you added (${m.sourceIds.length})</h3>${m.sourceIds.length?`<ul>${rows('source',m.sourceIds)}</ul>`:'<p>Open Articles &amp; sources to add an entire source.</p>'}</div>`,
 btn('Back to graph','close-modal','','small')+btn('Find '+noun+' angles','gw-find','spark','primary',busy()||!model.counts.nodes?'disabled':''),true);
}
async function gwChange(kind,id,remove=false){
 const scope=gwScope(kind,id);if(!scope||!editable())return;
 const m=gwMaterial(),nodes=new Set(m.nodeIds),sources=new Set(m.sourceIds);
 const drop=remove||(scope.nodes.every(i=>nodes.has(i))&&scope.sources.every(i=>sources.has(i)));
 for(const i of scope.nodes)drop?nodes.delete(i):nodes.add(i);
 for(const i of scope.sources)drop?sources.delete(i):sources.add(i);
 const material={...state.p.article_material,node_ids:[...nodes],source_ids:[...sources]},pid=state.p.id;
 state.p.article_material=material;queueSave({article_material:material});
 await flush();if(state.p?.id!==pid)return;
 if(remove)gwReviewMaterial();
 else{gmRefresh();toast(drop?'Removed from this '+gwItem()+'.':'Added to this '+gwItem()+'. You can keep exploring.');}
}
function gwOwn(){
 const a=selectedAngle(),m=gwMaterial(),existing=a?.motif===GW_MOTIF?a:null;
 showModal('Write your own angle','The notes and sources you added carry through to the outline.',
 `<div id="gw-direction" class="stack"><p>${m.nodeIds.length} selected notes · ${m.sourceIds.length} explicitly selected sources</p>
 <label for="gw-thesis">What should this ${gwItem()} argue or explore?</label><textarea rows="4" id="gw-thesis" maxlength="8000">${esc(existing?.thesis||'')}</textarea>
 <label for="gw-title-input">Working title</label><input id="gw-title-input" maxlength="200" value="${esc(existing?.title||'')}"></div>`,
 btn('Save angle','gw-save','check','primary',`data-id="${esc(existing?.id||'')}"`),true);
 $('#gw-thesis')?.focus();
}
function gwAngleEvidence(a){
 const p=state.p,ns=new Map(p.graph.nodes.map(n=>[n.id,n])),ss=new Map(p.sources.map(s=>[s.id,s])),edgeIds=new Set(a.edge_ids);
 const links=p.graph.edges.filter(e=>edgeIds.has(e.id));
 return `<details class="gw-evidence"><summary>Why this angle? · ${a.node_ids.length} notes · ${a.source_ids.length} sources</summary>
 ${links.length?`<ul>${links.map(e=>`<li>${esc(ns.get(e.source)?.label||e.source)} <em>${esc(e.relation.replaceAll('_',' '))}</em> ${esc(ns.get(e.target)?.label||e.target)}${e.description?`<p>${esc(e.description)}</p>`:''}</li>`).join('')}</ul>`:''}
 ${a.node_ids.length?`<h4>Notes behind this angle</h4><ul>${a.node_ids.map(id=>`<li>${esc(ns.get(id)?.label||id)}</li>`).join('')}</ul>`:''}
 ${a.source_ids.length?`<h4>Linked sources</h4>${a.source_ids.map(id=>btn(ss.get(id)?.title||id,'source','file','small ghost',`data-id="${esc(id)}"`)).join('')}`:'<p>No source is linked to this angle.</p>'}
 ${a.node_ids.length?btn('Show these notes in the graph','angle-graph','graph','small',`data-id="${esc(a.id)}"`):''}</details>`;
}
function gwSectionMaterial(s){
 const nodes=new Map(state.p.graph.nodes.map(n=>[n.id,n.label]));
 return `<div class="gw-section-material"><strong>Graph notes in this section</strong>${s.node_ids?.length?`<ul>${s.node_ids.map(id=>`<li>${esc(nodes.get(id)||id)}</li>`).join('')}</ul>`:'<p>No specific graph note assigned.</p>'}${btn('Choose notes and sources','gw-assign','list','small ghost',`data-id="${esc(s.id)}" ${busy()?'disabled':''}`)}</div>`;
}
function gwCoverage(p){
 const a=selectedAngle();if(!a)return '';
 const used=new Set(p.outline.flatMap(s=>s.node_ids||[])),usedSources=new Set(p.outline.flatMap(s=>s.source_ids||[]));
 const notes=new Map(p.graph.nodes.map(n=>[n.id,n.label])),sources=new Map(p.sources.map(s=>[s.id,s.title]));
 const ids=[...new Set([...(p.article_material?.node_ids||[]),...a.node_ids])].filter(id=>notes.has(id)&&!p.brief.excluded_nodes.includes(id));
 const sourceIds=new Set([...(p.article_material?.source_ids||[]),...a.source_ids]);
 const focus=new Set(ids);
 for(const n of p.graph.nodes)if(focus.has(n.id))for(const id of [...n.source_ids,...n.evidence.map(e=>e.source_id)])sourceIds.add(id);
 for(const e of p.graph.edges)if(focus.has(e.source)||focus.has(e.target))for(const id of [...e.source_ids,...e.evidence.map(v=>v.source_id)])sourceIds.add(id);
 const relevant=[...sourceIds].filter(id=>p.sources.some(s=>s.id===id&&s.enabled&&s.role!=='voice'));
 const missed=ids.filter(id=>!used.has(id)),unassigned=relevant.filter(id=>!usedSources.has(id));
 const unread=p.outline_read_source_ids?relevant.filter(id=>!p.outline_read_source_ids.includes(id)):null;
 const list=(title,rows)=>rows.length?`<h4>${esc(title)}</h4><ul>${rows.map(v=>`<li>${esc(v)}</li>`).join('')}</ul>`:'';
 return `<details class="gw-evidence gw-coverage"><summary>Outline coverage · ${ids.length-missed.length} of ${ids.length} notes assigned · ${relevant.length-unassigned.length} of ${relevant.length} sources assigned</summary>
 ${list('Notes without a section',missed.map(id=>notes.get(id)))}${list('Sources without a section',unassigned.map(id=>sources.get(id)))}
 ${unread===null?'<p>Passage coverage was not recorded for this outline.</p>':list('No source passage supplied to the outline model',unread.map(id=>sources.get(id)))}
 <p>Source assignments show where evidence is planned. Open a source to read the full text.</p></details>`;
}
function gwWords(id){
 gmEnsure();
 const p=state.p;
 if(GW.wordProject!==p.id){GW.wordPage=0;GW.wordProject=p.id;}
 const all=Object.values(GM.model.nodes).filter(n=>gwWordingButton(n)&&(!id?n.status!=='proposed':n.id===id)&&GM.model.nodeSources[n.id].some(sid=>GM.model.sourceById[sid]?.enabled&&GM.model.sourceById[sid]?.role!=='voice'));
 GW.wordPage=id?0:Math.min(Math.max(0,GW.wordPage),Math.max(0,Math.ceil(all.length/12)-1));
 const batch=all.slice(GW.wordPage*12,GW.wordPage*12+12);
 const pending=(p.note_suggestions||[]).filter(r=>!id||id===r.node_id);
 const previews=pending.map(r=>`<article class="gw-comparison"><h3>${esc(r.before_title)}</h3><div><section><h4>Current note</h4><strong>${esc(r.before_title)}</strong><p>${esc(r.before_description||'No description saved.')}</p></section>
 <section><h4>Suggested wording</h4><strong>${esc(r.title)}</strong><p>${esc(r.description)}</p><small>${esc(r.reading_role)}</small></section></div><blockquote>${esc(r.passage.quote)}<footer>${esc(GM.model.sourceById[r.passage.source_id]?.title||r.passage.source_id)}</footer></blockquote>
 <label><input type="checkbox" class="gw-apply-note" value="${esc(r.node_id)}"> Use this wording</label></article>`).join('');
 const form=batch.map(n=>`<label class="gw-check"><input class="gw-preview-note" type="checkbox" value="${esc(n.id)}" ${id?'checked':''}> ${esc(n.label)}</label>`).join('');
 showModal('Improve note wording','Compare each proposed title and explanation with the saved note and its source passage.',
 `<div id="gw-wording">${previews}${pending.length?btn('Apply checked changes','gw-word-apply','check','primary small'):''}
 <${pending.length?'details':'section'} class="gw-word-pick">${pending.length?'<summary>Preview more notes</summary>':'<h3>Choose notes to preview</h3>'}
 <p>${id?'The model reads the linked source text for this note.':'Choose up to twelve notes per review. Notes you edited yourself can be reviewed individually.'}</p>
 ${!id&&batch.length?btn('Check this page','gw-word-check','','small ghost'):''}${form||'<p>No linked source text is available for these notes. Use Edit saved note to supply your own wording.</p>'}
 ${!id&&all.length>12?`<div class="row">${btn('Previous notes','gw-word-prev','','small',GW.wordPage?'':'disabled')}<span>${GW.wordPage+1} of ${Math.ceil(all.length/12)}</span>${btn('Next notes','gw-word-next','','small',(GW.wordPage+1)*12>=all.length?'disabled':'')}</div>`:''}</${pending.length?'details':'section'}></div>`,
 btn('Close','close-modal','','small ghost')+btn('Preview checked notes','gw-word-run','pen','primary',batch.length?'':'disabled'),true);
}
const gwPriorProject=projectHTML;
projectHTML=function(){
 const markup=gwPriorProject(),p=state.p,step={angles:1,outline:2,write:3}[state.tab];
 if(p.mode==='science'||step===undefined||!p.graph.nodes.length)return markup;
 const a=selectedAngle(),noun=gwItem(),c=p.angle_search_coverage||{};
 const text=step===1?(c.patterns_sent?`The search found ${c.patterns_ranked} candidate patterns. The writing model received ${c.patterns_sent}, involving ${c.notes_sent} of ${c.eligible_notes} eligible notes.`:'Open an angle to inspect its argument and the graph links behind it.') :
  step===2?'Check which notes and sources each section develops. You can edit the outline before drafting.':'Edit the text here. Export the version you want to keep.';
 const next=step===1?btn('Create outline','gw-generate','list','primary',!a||busy()?'disabled':''):step===2?
 btn('Write draft from this outline','gw-draft','pen','primary',!p.outline.length||busy()?'disabled':''):
 (p.draft?btn('Export draft','export','download','primary small'):btn('Return to outline','tab','list','small','data-tab="outline"'));
 const title=step===1?`Choose your ${noun} angle`:step===2?'Review the outline':'Edit and export the draft';
 const settings=`<details class="gw-writing-settings"><summary>Writing settings</summary><div class="gw-actions">
  ${btn('Project brief','brief','settings','small ghost')}${btn(writingModeNames[p.mode]+' · Change','writing-mode','pen','small ghost')}
  ${step===3&&p.draft?btn('Review draft','run-review','check','small ghost',busy()?'disabled':''):''}</div></details>`;
 const guide=`<section class="gw-panel gw-stage"><div><h1>${title}</h1>${gwSteps(step)}<p>${esc(text)}</p></div><div class="gw-actions">${btn('Back to graph','tab','graph','small ghost','data-tab="graph"')}${next}</div>${settings}</section>`;
 return markup.replace('<div class="workspace-body">','<div class="workspace-body">'+guide+(step===2&&p.outline.length?gwCoverage(p):''));
};
const gwPriorAction=handleAction;
handleAction=async function(el){
 const action=el.dataset.action,p=state.p;
 if(!p||(p.mode==='science'&&!action.startsWith('gw-word-')))return gwPriorAction(el);
 const pid=p.id;
 if(action==='run-draft'&&selectedAngle()&&p.graph.nodes.length)return handleAction({dataset:{action:'gw-draft'}});
 if(action==='run-outline'&&selectedAngle()&&p.graph.nodes.length)return handleAction({dataset:{action:'gw-generate'}});
 if(action==='gw-material'){gsGuard(gwReviewMaterial);return;}
 if(action==='gw-question'){
  gsGuard(()=>showModal('Guide the angle search','Give the search a question to follow across your graph.',
   `<label for="gw-query">Optional question</label><textarea rows="3" maxlength="2000" id="gw-query">${esc(p.article_material.question)}</textarea>`,
   btn('Save question','gw-question-save','check','primary')));return;
 }
 if(action==='gw-question-save'){
  if(!editable())return;
  const article_material={...p.article_material,question:$('#gw-query').value.trim()};
  queueSave({article_material});await flush();if(state.p?.id===pid){closeModal();gmRefresh();}return;
 }
 if(action==='gw-use'||action==='gw-remove'){
  gsGuard(()=>gwChange(el.dataset.kind,el.dataset.id,action==='gw-remove').catch(e=>toast(e.message,true)));return;
 }
 if(action==='gw-find'||action==='gw-find-confirm'){
  if(!editable())return;
  gsGuard(()=>{
   if(action==='gw-find'&&p.angles.length){
    showModal('Find new angles?','GraphPaper will search the saved graph, including collapsed branches.',
     '<p>A new set of suggestions replaces the current angles. The previous set is kept in Versions.</p>',
     btn('Keep current angles','close-modal','','small ghost')+btn('Find new angles','gw-find-confirm','spark','primary'));return;
   }
   closeModal();startJob('angles').catch(e=>toast(e.message,true));
  });return;
 }
 if(action==='gw-own'){if(editable())gsGuard(gwOwn);return;}
 if(action==='gw-save'){
  if(!editable())return;
  const title=$('#gw-title-input').value.trim(),thesis=$('#gw-thesis').value.trim();
  if(!title||!thesis){modalError('Enter a working title and the argument or question.');return;}
  const existing=p.angles.find(a=>a.id===el.dataset.id);
  const a={...(existing||{}),id:existing?.id||uid(),title,thesis,motif:GW_MOTIF,decision:'author',score_engine:'author',score:null,
   node_ids:existing?.node_ids||[],edge_ids:existing?.edge_ids||[],source_ids:existing?.source_ids||[],questions:[],scores:{}};
  const angles=existing?p.angles.map(old=>old.id===a.id?a:old):[...p.angles,a];
  queueSave({angles,selected_angle:a.id});await flush();
  if(state.p?.id===pid){closeModal();state.tab='angles';render();}return;
 }
 if(action==='gw-generate'||action==='gw-confirm-outline'){
  if(!editable())return;
  if(action==='gw-generate'&&p.outline.length){
   showModal('Create a new outline?','Your current outline is saved in Versions. The draft stays in the editor.','',
    btn('Keep current outline','close-modal','','small ghost')+btn('Create new outline','gw-confirm-outline','list','primary'));return;
  }
  closeModal();await startJob('outline');return;
 }
 if(action==='gw-draft'||action==='gw-confirm-draft'){
  if(!editable())return;
  await flush();if(state.p?.id!==pid)return;
  const status=await api('/projects/'+pid+'/editorial/status');if(state.p?.id!==pid)return;
  if(!state.p.outline.length||status.outline_stale){
   showModal('Update the outline first','Your angle or material has changed. Check the outline against it before drafting.','',btn('Review outline','gw-back-outline','','small')+btn('Create updated outline','gw-confirm-outline','list','primary'));return;
  }
  if(action==='gw-draft'&&state.p.draft.trim()){
   showModal('Write a new draft?','Writing a new draft replaces the text in the editor. Your current draft stays in Versions.','',
    btn('Keep current draft','close-modal','','small ghost')+btn('Write new draft','gw-confirm-draft','pen','primary'));return;
  }
  closeModal();await startJob('draft');return;
 }
 if(action==='gw-back-outline'){closeModal();state.tab='outline';render();return;}
 if(action==='gw-assign'){
  if(!editable())return;
  const section=p.outline.find(s=>s.id===el.dataset.id);if(!section)return;
  const a=selectedAngle(),ids=new Set([...(a?.node_ids||[]),...p.article_material.node_ids,...(section.node_ids||[])]);
  const checks=(rows,selected,kind)=>rows.map(([id,label])=>`<label class="gw-check"><input type="checkbox" class="gw-assign-${kind}" value="${esc(id)}" ${selected.includes(id)?'checked':''}>${esc(label)}</label>`).join('');
  const notes=p.graph.nodes.filter(n=>ids.has(n.id)&&!p.brief.excluded_nodes.includes(n.id)).map(n=>[n.id,n.label]);
  const sources=p.sources.filter(s=>s.enabled&&s.role!=='voice').map(s=>[s.id,s.title]);
  showModal('Choose section material',section.title,`<h3>Graph notes</h3>${checks(notes,section.node_ids||[],'note')}<h3>Sources</h3>${checks(sources,section.source_ids,'source')}`,btn('Save section material','gw-assign-save','check','primary',`data-id="${esc(section.id)}"`),true);return;
 }
 if(action==='gw-assign-save'){
  const outline=p.outline.map(s=>s.id===el.dataset.id?{...s,node_ids:$$('.gw-assign-note:checked').map(i=>i.value),source_ids:$$('.gw-assign-source:checked').map(i=>i.value)}:s);
  queueSave({outline});await flush();if(state.p?.id===pid){closeModal();render();}return;
 }
 if(action==='gw-word-all'||action==='gw-word-one'||action==='gw-word-prev'||action==='gw-word-next'){
  if(!editable())return;
  gsGuard(()=>{if(action==='gw-word-prev')GW.wordPage--;if(action==='gw-word-next')GW.wordPage++;gwWords(action==='gw-word-one'?el.dataset.id:'');});return;
 }
 if(action==='gw-word-check'){for(const input of $$('.gw-preview-note'))input.checked=true;return;}
 if(action==='gw-word-run'){
  const ids=$$('.gw-preview-note:checked').map(i=>i.value);
  if(!ids.length){modalError('Check the notes whose wording you want to preview.');return;}
  closeModal();await startJob('note-wording',JSON.stringify({node_ids:ids}));return;
 }
 if(action==='gw-word-apply'){
  const ids=$$('.gw-apply-note:checked').map(i=>i.value);
  if(!ids.length){modalError('Choose the wording changes you want to keep.');return;}
  try{await gsApply('apply-wording',null,{node_ids:ids});closeModal();render();toast('Saved the checked wording changes.');}catch(error){modalError(error.message);}return;
 }
 return gwPriorAction(el);
};
function outlineIsStale(project){return !!project.outline.length&&!project.outline_context_hash;}
