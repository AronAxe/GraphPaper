/* The author chooses the starting material and the direction. Browsing never runs a job. */
'use strict';
const GW={pid:'',choosing:false,pending:null};
const GW_MOTIF='graph-author';
function gwItem(){return state.p?.mode==='fiction'?'story':'article';}
function gwReset(){
 if(GW.pid===state.p?.id)return;
 Object.assign(GW,{pid:state.p?.id||'',choosing:false,pending:null});
}
function gwResume(){
 if(state.p.mode==='science')return '';
 const a=selectedAngle();
 if(a?.motif!==GW_MOTIF)return '';
 return state.p.outline.length&&!outlineIsStale(state.p)?'outline':'direction';
}
function gwSteps(active){
 const steps=['Choose material','Set direction','Review outline','Write & export'];
 return `<ol class="gw-steps" aria-label="${gwItem()} writing steps">${steps.map((label,i)=>`<li ${i===active?'aria-current="step"':''}><span>${i+1}</span>${label}</li>`).join('')}</ol>`;
}
function gwPanel(){
 gwReset();
 const noun=gwItem(),scientific=state.p.mode==='science',resume=gwResume();
 if(scientific)return `<section class="gw-panel" aria-label="Manuscript workflow"><div><h2>Turn your research into a manuscript</h2><p>Screen and appraise your sources at the Research desk. Then create an outline and draft from that evidence.</p></div>${btn('Open Research desk','science-home','arrow','small')}</section>`;
 const hasMaterial=GM.model.counts.nodes||GM.model.sources.some(s=>s.enabled&&s.role!=='voice');
 const a=selectedAngle();
 const primary=GW.choosing?btn('Cancel selection','gw-cancel','','small ghost'):btn(resume?'Continue '+noun:'Start '+(noun==='article'?'an ':'a ')+noun,'gw-start','pen','primary small',busy()?'disabled':'');
 return `<section id="gw-start" class="gw-panel" aria-labelledby="gw-title"><div><h2 id="gw-title">Write ${noun==='article'?'an ':'a '}${noun} from this graph</h2>${gwSteps(resume==='outline'?2:resume?1:0)}</div><div class="gw-actions">${primary}</div>${GW.choosing?`<p class="gw-instruction" role="status">${hasMaterial?'Open a topic, idea or source below, then choose “Use for my '+noun+'”. This picks what to start from. It does not write or change anything yet.':'Add material first. Then return here to choose what your '+noun+' will cover.'}</p>`:resume?`<p class="gw-current">Working direction <strong>${esc(a.title)}</strong> ${btn('Choose different material','gw-pick','','small ghost')}</p>`:''}</section>`;
}
function gwUse(kind,id){
 if(state.p.mode==='science'||busy())return '';
 const scope=GraphMap.writingScope(GM.model,kind,id,state.p.brief.excluded_nodes);
 if(!scope)return '';
 return btn('Use for my '+gwItem(),'gw-use','pen',GW.choosing?'primary small':'small',`data-kind="${kind}" data-id="${esc(id)}"`);
}
function gwShowDirection(scope,existing){
 const p=state.p,noun=gwItem();
 GW.pending={pid:p.id,scope,existing:existing?.id||''};
 const included=(scope.nodeIds||[]).map(id=>GM.model.nodes[id]?.label).filter(Boolean);
 const sources=(scope.sourceIds||[]).map(id=>GM.model.sourceById[id]?.title).filter(Boolean);
 const items=(values,max)=>values.slice(0,max).map(value=>`<li>${esc(value)}</li>`).join('')+(values.length>max?`<li>${values.length-max} more</li>`:'');
 const replacement=p.outline.length?`<p class="notice">This project already has an outline. Generating a new outline replaces the working outline, not the draft. The previous version stays in Version history.</p>`:'';
 showModal('2 · Set your direction','Tell GraphPaper what to write about before asking it to create an outline.',
  `<div id="gw-direction" class="stack"><div class="gw-scope-summary"><span class="caps">Starting material</span><strong>${esc(scope.title)}</strong>${included.length?`<p>${included.length}${scope.available>included.length?' of '+scope.available:''} saved ${included.length===1?'idea':'ideas'}</p><ul>${items(included,4)}</ul>`:''}${sources.length?`<p>${sources.length} linked ${sources.length===1?'source':'sources'} will be prioritized</p><ul>${items(sources,3)}</ul>`:'<p>No enabled source is attached to these notes. Check claims against sources before using them.</p>'}</div><div><label for="gw-thesis">${noun==='story'?'What should this story set in motion?':'What question or argument should this article develop?'}</label><textarea id="gw-thesis" rows="3" maxlength="8000" required placeholder="One sentence is enough.">${esc(existing?.thesis||'')}</textarea></div><div><label for="gw-title-input">Working title</label><input id="gw-title-input" maxlength="200" value="${esc((existing?.title||scope.title).slice(0,200))}"></div>${replacement}<p class="hint">Create outline uses your selected writing model. It makes a plan you can edit, not a finished ${noun}.</p></div>`,
  btn('Save direction only','gw-save','','small ghost')+btn('Create outline','gw-outline','list','primary'),true);
 $('#gw-thesis')?.focus();
}
function gwPick(){
 GW.choosing=true;
 if(GM.view!=='map'){GM.view='map';GS.scopeIds=null;document.body.classList.remove('graph-expanded');}
 if(!GM.model.counts.nodes){GM.section='sources';GM.sourceId='';GM.nodeId='';GM.query='';GM.page=0;}
 gmRefresh();
 const first=$('.gm-topics-tree [data-action="gm-open-group"], .gm-topics-tree [data-action="gm-open-node"], #gm-main [data-action="gm-open-source"]');
 (first||$('#gm-search'))?.focus({preventScroll:true});
}
async function gwSave(generate){
 const p=state.p,draft=GW.pending;
 if(!draft||draft.pid!==p.id||!editable())return;
 const direction=$('#gw-thesis')?.value.trim(),title=$('#gw-title-input')?.value.trim();
 if(!direction){modalError('Enter the question, argument or premise first.');$('#gw-thesis')?.focus();return;}
 if(!title){modalError('Enter a working title.');$('#gw-title-input')?.focus();return;}
 const modal=$('#gw-direction')?.closest('.modal');
 for(const button of $$('[data-action^="gw-"]',modal))button.disabled=true;
 try{
  await flush();
  if(state.p?.id!==draft.pid||GW.pending!==draft||!modal?.isConnected)return;
  const project=state.p;
  const existing=project.angles.find(a=>a.id===draft.existing);
  if(!existing&&project.angles.length>=100){modalError('This project has 100 saved directions. Edit an existing direction in the Angles tab.');return;}
  const scope=draft.scope,eligible=new Set(project.sources.filter(s=>s.enabled&&s.role!=='voice').map(s=>s.id));
  const valid=new Set(project.graph.nodes.filter(n=>!project.brief.excluded_nodes.includes(n.id)).map(n=>n.id));
  const nodes=scope.nodeIds.filter(id=>valid.has(id)),sources=scope.sourceIds.filter(id=>eligible.has(id));
  if(!nodes.length&&!sources.length){modalError('That material is no longer available. Close this dialog and choose another starting point.');return;}
  const id=existing?.id||uid();
  const angle={id,title,thesis:direction,hook:'',why:'Starting material chosen by the author in the Graph tab.',motif:GW_MOTIF,node_ids:nodes,edge_ids:[],source_ids:sources,questions:[],counterargument:'',scores:{},decision:'author',score_engine:'author',score:null};
  const angles=existing?project.angles.map(a=>a.id===id?angle:a):[...project.angles,angle];
  // Use the ordinary revision guard. This update leaves graph, sources, outline and draft alone.
  queueSave({angles,selected_angle:id});
  await flush();
  if(state.p?.id!==draft.pid||GW.pending!==draft)return;
  GW.pending=null;GW.choosing=false;
  closeModal();
  state.tab='angles';
  render();
  if(generate)await startJob('outline');
 }finally{
  if(modal?.isConnected)for(const button of $$('[data-action^="gw-"]',modal))button.disabled=false;
 }
}
const gwPriorProject=projectHTML;
projectHTML=function(){
 const markup=gwPriorProject(),a=selectedAngle(),step={angles:1,outline:2,write:3}[state.tab];
 if(state.p.mode==='science'||a?.motif!==GW_MOTIF||step===undefined)return markup;
 const text=[
  '',
  'Your direction and starting material are saved. Create an outline before writing.',
  'Check the order, purpose and sources of each section. When you are ready, write a draft from this outline.',
  state.p.draft?'Read and edit the draft. Export it when you are ready for a Word, Markdown, HTML or PDF file.':'Write your draft here, or go back to the outline to generate one.'
 ][step];
 const next=step===3?(state.p.draft?btn('Export draft','export','download','small'):btn('Return to outline','tab','list','small','data-tab="outline"')):step===2&&!outlineIsStale(state.p)&&state.p.outline.length?
  btn('Write draft from this outline','gw-draft','pen','primary small',busy()?'disabled':''):
  btn(step===1?'Create outline':'Update outline for this direction','gw-generate','list','primary small',busy()?'disabled':'');
 const title=step===1?'Set your direction':step===2?'Review the outline':'Edit and export the draft';
 const guide=`<section class="gw-panel gw-stage" aria-label="Graph-to-draft workflow"><div><h1>${title}</h1><p>${esc(text)}</p>${gwSteps(step)}</div><div class="gw-actions">${btn('Project brief','brief','settings','small ghost')}${next}</div></section>`;
 return markup.replace('<div class="workspace-body">','<div class="workspace-body">'+guide);
};
const gwPriorAction=handleAction;
handleAction=async function(el){
 let action=el.dataset.action;
 if(state.p?.mode!=='science'&&selectedAngle()?.motif===GW_MOTIF){
  if(action==='run-outline')action='gw-generate';
  if(action==='run-draft')action='gw-draft';
 }
 if(!state.p||!action.startsWith('gw-'))return gwPriorAction(el);
 gwReset();
 if(action==='gw-cancel'){GW.choosing=false;gmRefresh();$('#gw-start [data-action="gw-start"]')?.focus();return;}
 if(action==='gw-start'||action==='gw-pick'){
  if(!editable())return;
  gsGuard(()=>{
   const resume=action==='gw-start'&&gwResume();
   if(resume==='outline'){state.tab='outline';render();window.scrollTo(0,0);return;}
   if(resume){const a=selectedAngle();gwShowDirection({title:a.title,nodeIds:a.node_ids,sourceIds:a.source_ids},a);return;}
   gwPick();
  });return;
 }
 if(action==='gw-use'){
  if(!editable())return;
  gsGuard(()=>{const scope=GraphMap.writingScope(GM.model,el.dataset.kind,el.dataset.id,state.p.brief.excluded_nodes);if(scope)gwShowDirection(scope);});
  return;
 }
 if(action==='gw-save'||action==='gw-outline'){
  try{await gwSave(action==='gw-outline');}catch(error){modalError(error.message);}
  return;
 }
 if(action==='gw-generate'){
  if(!editable())return;
  if(state.p.outline.length){
   showModal('Create a new outline?','Your draft will stay as it is.','<p>The new outline becomes the working outline. The previous version remains in Version history.</p>',btn('Keep existing outline','close-modal','','small ghost')+btn('Create new outline','gw-confirm-outline','list','primary'));
   return;
  }
  await startJob('outline');return;
 }
 if(action==='gw-confirm-outline'){closeModal();await startJob('outline');return;}
 if(action==='gw-draft'){
  if(!editable())return;
  const pid=state.p.id;
  await flush();
  if(state.p?.id!==pid)return;
  const status=await api('/projects/'+pid+'/editorial/status');
  if(state.p?.id!==pid)return;
  if(!state.p.outline.length||status.outline_stale){toast('Create or update the outline for this direction first.',true);return;}
  if(state.p.draft.trim()){
   showModal('Write a new draft?','This project already contains a draft.','<p>Writing a new draft replaces the text in the editor. Your current draft stays in Version history.</p>',btn('Keep current draft','close-modal','','small ghost')+btn('Write new draft','gw-confirm-draft','pen','primary'));
   return;
  }
  await startJob('draft');return;
 }
 if(action==='gw-confirm-draft'){closeModal();await startJob('draft');}
};
function outlineIsStale(project){
 // An angle change invalidates this hash on save. The draft action also
 // asks the server about other changes (including to selected notes).
 return !!project.outline.length&&!project.outline_context_hash;
}
