/* Continue an existing manuscript, with inspectable source matches. */
'use strict';

const articleUI = {
 file:null, importing:false, origin:null, dialogId:0, filter:'all', query:'', page:0,
 reviewedProject:'', currentReference:'', handledJob:''
};
const articleFormats='.doc,.docx,.md,.markdown,.pdf';
const articleStatuses={pending:'Waiting for lookup',matched:'Matched',ambiguous:'Choose a match',not_found:'Not found',unavailable:'Lookup unavailable',manual:'Selected by you',ignored:'Skipped'};
const articlePreviousBusy=busy;
busy=function(){return articleUI.importing||articlePreviousBusy();};
const articlePreviousPaintJob=paintJob;
paintJob=function(){
 if(articleUI.importing){
  const slot=$('#job-slot');
  if(slot)slot.innerHTML='<div class="job-bar"><div class="row"><span class="loader"></span><div class="job-message">Importing your article… Your current draft stays recoverable in Versions.</div></div></div>';
  return;
 }
 articlePreviousPaintJob();
};

function articleCounts(imported){
 const counts={found:0,review:0,missing:0,unavailable:0,pending:0,ignored:0};
 for(const ref of imported?.references||[]){
  if(['matched','manual'].includes(ref.status))counts.found++;
  else if(ref.status==='ambiguous')counts.review++;
  else if(ref.status==='not_found')counts.missing++;
  else if(ref.status==='unavailable')counts.unavailable++;
  else if(ref.status==='ignored')counts.ignored++;
  else counts.pending++;
 }
 return counts;
}
function articleSummary(imported){
 const c=articleCounts(imported),parts=[`${c.found} matched`];
 if(c.review)parts.push(`${c.review} to review`);
 if(c.missing)parts.push(`${c.missing} not found`);
 if(c.unavailable)parts.push(`${c.unavailable} unavailable`);
 if(c.pending)parts.push(`${c.pending} awaiting lookup`);
 if(c.ignored)parts.push(`${c.ignored} skipped`);
 return parts.join(' · ');
}
function articleEntryHTML(){
 const imported=state.p?.article_import;
 if(!imported)return `<section class="article-entry"><div class="article-entry-icon">${icon('pen')}</div><div class="spacer"><h2>Already working on an article?</h2><p>Bring in your draft, find its cited sources, and continue writing with its knowledge graph.</p></div>${btn('Import article','article-import','upload','small',busy()?'disabled':'')}</section>`;
 return `<section class="article-entry imported"><div class="article-entry-icon">${icon('file')}</div><div class="spacer"><h2>Continue your imported article</h2><p class="article-filename">${esc(imported.filename)}</p><p>${esc(articleSummary(imported))}</p></div><div class="row wrap">${btn('Review citations','article-references','link','small')}${btn('View graph','tab','graph','small ghost','data-tab="graph"')}${btn('Import article','article-import','upload','small ghost',busy()?'disabled':'')}</div></section>`;
}

const articlePreviousWelcome=welcomeHTML;
welcomeHTML=function(){
 return articlePreviousWelcome().replace('<div class="welcome-grid">',`<section class="article-welcome"><div><h2>Pick up where you left off.</h2><p>Import an article from Word, Markdown or PDF. Keep writing, with its sources connected.</p></div>${btn('Import an article','article-import','upload','primary')}</section><div class="welcome-grid">`);
};
const articlePreviousSources=sourcesHTML;
sourcesHTML=function(){return articleEntryHTML()+articlePreviousSources();};
const articlePreviousWrite=writeHTML;
writeHTML=function(){return articleEntryHTML()+articlePreviousWrite();};
const articlePreviousGraph=graphHTML;
graphHTML=function(){
 const imported=state.p?.article_import;
 return (imported?`<div class="article-graph-note"><span>${icon('file')} ${esc(imported.filename)} · ${esc(articleSummary(imported))}</span>${btn('Review citations','article-references','link','small ghost')}</div>`:'')+articlePreviousGraph();
};

function articleImportDialog(){
 articleUI.file=null;articleUI.origin=state.p?.id||null;articleUI.dialogId++;
 const current=state.p;
 let localModel=false;try{localModel=['localhost','127.0.0.1','[::1]'].includes(new URL(state.settings.base_url).hostname);}catch{}
 const modelReady=!!(state.settings.model||state.settings.provider==='codex')&&!!(state.settings.allow_cloud||localModel);
 showModal('Continue an existing article','Import the draft you have already written and connect the sources it mentions.',`
 <fieldset id="article-import-fields" class="article-import-fields">
  <div class="article-file-drop" id="article-file-drop">
   ${icon('upload')}
   <label for="article-file">Choose your article or drop it here</label>
   <input id="article-file" type="file" accept="${articleFormats}">
   <p>Word (.doc, .docx), Markdown (.md), or PDF · up to 20 MB</p>
   <p id="article-selected-file" class="article-selected-file" role="status">No file selected</p>
  </div>
  <div class="form-grid mt20">
   <div class="form-full"><label for="article-destination">Import into</label><select id="article-destination">${current?`<option value="current">This project · ${esc(current.title)}</option>`:''}<option value="new">A new project</option></select></div>
   <div id="article-new-fields" class="form-full article-new-fields" ${current?'hidden':''}>
    <div><label for="article-title">Project title</label><input id="article-title" maxlength="200" placeholder="Use the article’s title"></div>
    <div><label for="article-mode">Writing mode</label><select id="article-mode">${[['nonfiction','Nonfiction'],['science','Science'],['polemic','Polemic'],['fiction','Fiction']].map(([value,label])=>`<option value="${value}" ${value===(current?.mode||'nonfiction')?'selected':''}>${label}</option>`).join('')}</select></div>
   </div>
   <div class="form-full" id="article-replace-field" ${current?.draft?.trim()?'':'hidden'}><label class="checkbox-row"><input id="article-replace" type="checkbox"><span>Replace this project’s current draft. Keep its previous text in Versions.</span></label></div>
  </div>
  <div class="article-options mt20">
   <label class="checkbox-row"><input id="article-resolve" type="checkbox" checked><span><strong>Find the sources already cited</strong><small>Look up reference details and source links online. Uncertain matches remain available for your review.</small></span></label>
   <label class="checkbox-row"><input id="article-fulltext" type="checkbox"><span><strong>Retrieve available full text</strong><small>Also try accessible copies of matched papers. An abstract or reference-only record remains labelled as such.</small></span></label>
   <label class="checkbox-row"><input id="article-build-graph" type="checkbox" ${modelReady?'checked':'disabled'}><span><strong>Extract ideas and claims</strong><small>${modelReady?'Build the full knowledge graph after import, using your configured model and normal request budget.':'Connect a model and allow the selected material in Connections to enable this option. You can also use Build knowledge graph after import.'}</small></span></label>
  </div>
  <p class="article-import-note">Your text becomes the editable draft. Its sections and citations are connected in the graph immediately. You can then use Build knowledge graph to extract ideas and claims with your configured model.</p>
  <p class="article-import-note">Importing and source lookup make no AI calls. Lookup sends citation details to research services and visits cited public links. PDF layout may need a quick tidy-up; scanned PDFs need OCR first.</p>
 </fieldset>`,btn('Import article','article-submit','upload','primary','disabled'),true);
 const drop=$('#article-file-drop');
 drop.addEventListener('dragover',event=>{event.preventDefault();if(!articleUI.importing)drop.classList.add('drag');});
 drop.addEventListener('dragleave',()=>drop.classList.remove('drag'));
 drop.addEventListener('drop',event=>{
  event.preventDefault();drop.classList.remove('drag');if(articleUI.importing)return;
  const files=[...event.dataTransfer.files];
  if(files.length!==1){modalError('Choose one article to import.');return;}
  try{articleSelectFile(files[0]);}catch(error){modalError(error.message);}
 });
}
function articleSelectFile(file){
 articleUI.file=null;
 const submit=$('[data-action="article-submit"]');if(submit)submit.disabled=true;
 if(!file)return;
 if(file.size>20*1024*1024)throw new Error('The article exceeds 20 MB. Choose a smaller file.');
 if(!/\.(?:docx?|md|markdown|pdf)$/i.test(file.name))throw new Error('Choose a Word (.doc or .docx), Markdown, or PDF article.');
 articleUI.file=file;
 $('#article-selected-file').textContent=file.name+' · '+(file.size<1024*1024?Math.max(1,Math.round(file.size/1024))+' KB':(file.size/(1024*1024)).toFixed(1)+' MB');
 const title=$('#article-title');if(title&&!title.dataset.edited)title.value=file.name.replace(/\.[^.]+$/,'').replace(/[_-]+/g,' ').slice(0,200);
 if(submit)submit.disabled=false;
 const status=$('#modal-status');if(status){status.textContent='';status.classList.remove('error-inline');}
}
function articleDestinationChanged(){
 const create=$('#article-destination')?.value==='new';
 $('#article-new-fields').hidden=!create;
 $('#article-replace-field').hidden=create||!state.p?.draft?.trim();
}

async function articleSubmit(el){
 if(articleUI.importing)return;
 if(!articleUI.file)throw new Error('Choose the article you want to import.');
 if(!editable())return;
 const file=articleUI.file,create=$('#article-destination').value==='new';
 const origin=articleUI.origin,dialogId=articleUI.dialogId;
 if((state.p?.id||null)!==origin)throw new Error('The selected project changed. Close this dialog and import into the intended project.');
 const replace=!!$('#article-replace')?.checked;
 if(!create&&state.p.draft.trim()&&!replace)throw new Error('Choose a new project or confirm replacing the current draft. Its previous version will be kept.');
 const title=$('#article-title').value.trim()||file.name.replace(/\.[^.]+$/,'').slice(0,200)||'Imported article';
 const mode=$('#article-mode').value,resolve=$('#article-resolve').checked,fulltext=resolve&&$('#article-fulltext').checked,buildGraph=!!$('#article-build-graph')?.checked;
 el.disabled=true;
 try{await flush();}catch(error){if(el.isConnected)el.disabled=false;throw error;}
 if((state.p?.id||null)!==origin){if(el.isConnected)el.disabled=false;throw new Error('The selected project changed before the import started.');}
 const version=state.p?.version;
 articleUI.importing=true;el.disabled=true;$('#article-import-fields').disabled=true;
 $('#modal-status').textContent='Reading your article and preparing its draft and graph…';
 render();
 const form=new FormData();form.append('file',file);form.append('resolve_sources',String(resolve));form.append('fetch_fulltext',String(fulltext));form.append('build_graph',String(buildGraph));
 if(create){form.append('title',title);form.append('mode',mode);}
 else {form.append('version',String(version));form.append('replace_draft',String(replace));}
 try{
  const result=await api(create?'/article/file':'/projects/'+origin+'/article/file',form);
  const project=result.project;
  if((state.p?.id||null)!==origin||articleUI.dialogId!==dialogId||!$('#article-import-fields')){
   const summary={id:project.id,title:project.title,mode:project.mode,updated:project.updated,version:project.version,demo:project.demo,sources:project.sources.length,words:words(project.draft),nodes:project.graph.nodes.length};
   const index=state.projects.findIndex(value=>value.id===project.id);
   if(index<0)state.projects.unshift(summary);else state.projects[index]={...state.projects[index],...summary};
   if(state.p?.id===project.id&&!Object.keys(pending).length){state.p=project;if(result.job){state.job=result.job;poll();}}
   render();toast('Imported '+file.name+'. Open '+project.title+' to continue.');return;
  }
  closeModal();await setProject(project,'write');
  if(result.job){state.job=result.job;render();poll();}
  articleUI.file=null;
  toast(result.job?(resolve?(buildGraph?'Article imported. Finding sources and building the knowledge graph…':'Article imported. Looking up its cited sources…'):'Article imported. Building the knowledge graph…'):'Article imported. Your draft and graph are ready.');
 }finally{
  articleUI.importing=false;
  if(el.isConnected)el.disabled=!articleUI.file;
  const fields=$('#article-import-fields');if(fields)fields.disabled=false;
  render();
 }
}

function articleStatusHTML(ref){
 return `<span class="chip ${['matched','manual'].includes(ref.status)?'green':['ambiguous','unavailable','not_found'].includes(ref.status)?'gold':''}">${esc(articleStatuses[ref.status]||ref.status)}</span>`;
}
function articleStatsHTML(imported){
 const c=articleCounts(imported);
 return `<div class="article-stats">${[['found','Matched'],['review','Need review'],['missing','Not found'],['unavailable','Unavailable'],['pending','Pending'],['ignored','Skipped']].map(([key,label])=>`<div><strong>${fmt(c[key])}</strong><span>${label}</span></div>`).join('')}</div>`;
}
function articleFilteredRefs(){
 const refs=state.p?.article_import?.references||[],query=articleUI.query.trim().toLocaleLowerCase();
 return refs.filter(ref=>{
  if(articleUI.filter==='attention'&&['matched','manual','ignored'].includes(ref.status))return false;
  if(articleUI.filter==='matched'&&!['matched','manual'].includes(ref.status))return false;
  if(articleUI.filter==='ignored'&&ref.status!=='ignored')return false;
  return !query||[ref.raw,ref.title,ref.label,ref.doi,ref.url].join(' ').toLocaleLowerCase().includes(query);
 });
}
function articleReferenceRowsHTML(){
 const refs=articleFilteredRefs(),size=25;
 articleUI.page=Math.min(articleUI.page,Math.max(0,Math.ceil(refs.length/size)-1));
 const start=articleUI.page*size;
 return `<div class="article-reference-list">${refs.slice(start,start+size).map(ref=>{
  const source=state.p.sources.find(s=>s.id===ref.source_id);
  return `<article class="article-reference-row"><div class="row between wrap"><strong>${esc(ref.label||'Reference')}</strong>${articleStatusHTML(ref)}</div><p class="article-raw-citation">${esc(ref.raw)}</p>${ref.reason?`<p class="article-ref-note">${esc(ref.reason)}</p>`:''}${source?`<p class="article-linked-title">${icon('link')} ${esc(source.id)} · ${esc(source.title)}</p>`:''}<div class="row wrap mt12">${btn('Review reference','article-reference','eye','small',`data-id="${esc(ref.id)}"`)}${source?btn('Read source','source','file','small ghost',`data-id="${esc(source.id)}"`):''}<span class="article-ref-note">${ref.mentions?.length?`${ref.mentions.length} citation location${ref.mentions.length===1?'':'s'}`:'No in-text location identified'}</span></div></article>`;
 }).join('')||'<p class="article-ref-note mt20">No references match this view.</p>'}</div><div class="article-pagination"><span>${refs.length?start+1:0}–${Math.min(start+size,refs.length)} of ${fmt(refs.length)}</span><div class="row">${btn('Previous','article-page-prev','','small ghost',articleUI.page===0?'disabled':'')}${btn('Next','article-page-next','','small ghost',start+size>=refs.length?'disabled':'')}</div></div>`;
}
function articleReferencesDialog(reset=false){
 const imported=state.p?.article_import;
 if(!imported)throw new Error('Import an article first.');
 if(reset||articleUI.reviewedProject!==state.p.id){articleUI.filter='all';articleUI.query='';articleUI.page=0;}
 articleUI.reviewedProject=state.p.id;articleUI.currentReference='';
 showModal('Sources already in your article',imported.filename,`${articleStatsHTML(imported)}
 <p class="article-ref-note">Review uncertain matches, read retrieved material, or link a reference to a source you already have. A source match identifies the work; it does not check every claim it is cited for.</p>
 ${imported.warnings?.length?`<details class="article-import-warnings"><summary>Import notes (${imported.warnings.length})</summary>${imported.warnings.map(value=>`<p>${esc(value)}</p>`).join('')}</details>`:''}
 ${busy()?'<p class="article-ref-note mt12" role="status">Lookup is running. Close this dialog to see progress; reopen it when the job finishes for the latest results.</p>':''}
 <div class="article-reference-controls"><div><label for="article-ref-filter">Show</label><select id="article-ref-filter">${[['all','All references'],['attention','Need attention'],['matched','Matched'],['ignored','Skipped']].map(([value,label])=>`<option value="${value}" ${articleUI.filter===value?'selected':''}>${label}</option>`).join('')}</select></div><div class="spacer"><label for="article-ref-query">Find a reference</label><input id="article-ref-query" type="search" value="${esc(articleUI.query)}" placeholder="Title, author, DOI…"></div></div>
 <div id="article-reference-results">${articleReferenceRowsHTML()}</div>
 ${!imported.references.length?'<div class="notice">No reference entries or source links were detected. Your draft is still imported. Add sources through the source library or use Find sources.</div>':''}
 <label class="checkbox-row mt12"><input id="article-retry-fulltext" type="checkbox" ${busy()?'disabled':''}><span>Also retrieve available full text for matched papers</span></label>`,btn('Find sources','science-home','search','small ghost')+btn('Look up references','article-resolve','refresh','primary small',busy()||!imported.references.length?'disabled':''),true);
}
function articlePublicURL(value){
 try{const parsed=new URL(value);return ['http:','https:'].includes(parsed.protocol)&&!parsed.username&&!parsed.password?parsed.href:'';}catch{return '';}
}
function articleCandidateHTML(ref,record){
 const meta=record.metadata||{},authors=(meta.authors||[]).map(author=>author.literal||[author.given,author.family].filter(Boolean).join(' ')).join('; ');
 const url=articlePublicURL(meta.url||(meta.doi?'https://doi.org/'+meta.doi:''));
 const scope={metadata:'Reference details only',abstract:'Abstract available',full_text:'Full text available',user_supplied:'Uploaded text'}[meta.content_scope]||'Reference details';
 return `<section class="article-candidate"><h3>${esc(meta.title)}</h3><p>${esc(authors||'Author not supplied')}${meta.year?' · '+esc(meta.year):''}</p>${meta.journal?`<p>${esc(meta.journal)}</p>`:''}${meta.doi?`<p class="article-candidate-id">DOI: ${esc(meta.doi)}</p>`:''}<div class="row wrap mt12"><span class="chip">${esc(scope)}</span>${meta.preprint?'<span class="chip gold">Preprint</span>':''}${meta.retracted?'<span class="chip gold">Retraction flagged</span>':''}</div>${record.abstract?`<details class="mt12"><summary>Read abstract</summary><p>${esc(record.abstract)}</p></details>`:''}<div class="row wrap mt12">${btn('Use this match','article-select','check','small',`data-id="${esc(ref.id)}" data-record="${esc(record.id)}" ${busy()||meta.retracted?'disabled':''}`)}${url?`<a href="${esc(url)}" target="_blank" rel="noopener noreferrer" class="text-link">Open source record</a>`:''}</div></section>`;
}
function articleReferenceDialog(id){
 const ref=state.p?.article_import?.references.find(value=>value.id===id);
 if(!ref)throw new Error('This reference is no longer available. Reopen the citation review.');
 articleUI.currentReference=id;articleUI.reviewedProject=state.p.id;
 const source=state.p.sources.find(value=>value.id===ref.source_id),eligible=state.p.sources.filter(value=>value.enabled&&value.role==='evidence'&&!value.scholarly?.retracted);
 const url=articlePublicURL(ref.url);
 showModal('Review an existing reference',ref.label||'From your imported article',`
 <div class="row wrap">${articleStatusHTML(ref)}${ref.match_method?`<span class="article-ref-note">${esc(ref.match_method.replaceAll('_',' '))}</span>`:''}</div>
 <blockquote class="article-original-reference">${esc(ref.raw)}</blockquote>
 ${ref.reason?`<p class="article-ref-note">${esc(ref.reason)}</p>`:''}
 ${ref.warnings?.map(warning=>`<p class="notice">${esc(warning)}</p>`).join('')||''}
 ${source?`<section class="article-current-match"><h3>Linked source</h3><p>${esc(source.id)} · ${esc(source.title)}</p><p class="article-ref-note">${esc((source.scholarly?.content_scope||'user_supplied').replaceAll('_',' '))}</p>${btn('Read source','source','file','small',`data-id="${esc(source.id)}"`)}</section>`:''}
 ${url?`<p class="mt12"><a href="${esc(url)}" target="_blank" rel="noopener noreferrer" class="text-link">Open cited link</a></p>`:''}
 ${(ref.candidates||[]).length?`<h3 class="mt20">Possible matches</h3><div class="article-candidates">${ref.candidates.map(record=>articleCandidateHTML(ref,record)).join('')}</div>`:''}
 <section class="article-link-existing"><h3>Use a source from this project</h3><label for="article-existing-source">Choose the work this reference identifies</label><select id="article-existing-source" ${!eligible.length||busy()?'disabled':''}><option value="">Select a source…</option>${eligible.map(value=>`<option value="${esc(value.id)}" ${value.id===ref.source_id?'selected':''}>${esc(value.id)} · ${esc(value.title)}</option>`).join('')}</select>${btn('Link this source','article-link','link','small mt12',`data-id="${esc(ref.id)}" ${!eligible.length||busy()?'disabled':''}`)}${!eligible.length?'<p class="article-ref-note mt12">Add the missing source through the source library, then return here to link it.</p>':''}</section>
 ${ref.mentions?.length?`<details class="article-import-warnings"><summary>Where the article mentions it (${ref.mentions.length})</summary>${ref.mentions.slice(0,30).map(mention=>`<blockquote>${esc(mention.text)}</blockquote>`).join('')}${ref.mentions.length>30?'<p>Showing the first 30 citation locations.</p>':''}</details>`:''}`,btn('All references','article-references','list','small ghost')+btn('Retry lookup','article-retry','refresh','small',`data-id="${esc(ref.id)}" ${busy()?'disabled':''}`)+(ref.status==='ignored'?'':btn('Skip this reference','article-ignore','','small ghost',`data-id="${esc(ref.id)}" ${busy()?'disabled':''}`)),true);
}

async function articleResolve(fetchFulltext=false){
 if(!editable())return;
 const pid=state.p.id;await flush();if(state.p?.id!==pid)return;
 const job=await api('/projects/'+pid+'/article/resolve',{version:state.p.version,fetch_fulltext:fetchFulltext});
 if(state.p?.id!==pid)return;
 closeModal();state.job=job;render();poll();
}
async function articleReferenceAction(el,action){
 if(!editable())return;
 const pid=state.p.id,id=el.dataset.id,payload={action};
 if(action==='select')payload.record_id=el.dataset.record;
 if(action==='link'){
  payload.source_id=$('#article-existing-source').value;
  if(!payload.source_id)throw new Error('Choose the source that this reference identifies.');
 }
 el.disabled=true;
 try{
  await flush();if(state.p?.id!==pid)return;
  const project=await api('/projects/'+pid+'/article/references/'+encodeURIComponent(id),{version:state.p.version,...payload});
  if(state.p?.id!==pid)return;
  state.p=project;syncSummary();render();
  if(action==='retry'){await articleResolve(false);return;}
  articleReferenceDialog(id);
  const updated=project.article_import.references.find(value=>value.id===id);
  toast(action==='ignore'?'Reference skipped. Its original text is kept.':updated?.status==='manual'?'Source linked to the article.':updated?.reason||'Reference still needs review.');
 }finally{if(el.isConnected)el.disabled=false;}
}

const articlePreviousAction=handleAction;
handleAction=async function(el){
 const action=el.dataset.action;
 if(!action?.startsWith('article-'))return articlePreviousAction(el);
 if(action==='article-import'){if(!editable()||articleUI.importing)return;await flush();articleImportDialog();return;}
 if(action==='article-submit'){await articleSubmit(el);return;}
 if(action==='article-references'){await flush();articleReferencesDialog();return;}
 if(action==='article-reference'){articleReferenceDialog(el.dataset.id);return;}
 if(action==='article-resolve'){await articleResolve(!!$('#article-retry-fulltext')?.checked);return;}
 if(action==='article-page-prev'||action==='article-page-next'){
  articleUI.page=Math.max(0,articleUI.page+(action.endsWith('prev')?-1:1));
  const results=$('#article-reference-results');if(results){results.innerHTML=articleReferenceRowsHTML();results.scrollIntoView({block:'start'});}return;
 }
 if(['article-select','article-link','article-ignore','article-retry'].includes(action))await articleReferenceAction(el,action.slice('article-'.length));
};
const articlePreviousRender=render;
render=function(){
 const finished=state.job?.action==='article-resolve'&&!['queued','running'].includes(state.job.state)&&articleUI.handledJob!==state.job.id;
 const reportOpen=!!$('#article-reference-results'),referenceOpen=!!$('.article-original-reference'),referenceId=articleUI.currentReference;
 articlePreviousRender();
 if(finished){
  articleUI.handledJob=state.job.id;
  if(articleUI.reviewedProject===state.p?.id){
   if(reportOpen)articleReferencesDialog();
   else if(referenceOpen&&state.p.article_import?.references.some(ref=>ref.id===referenceId))articleReferenceDialog(referenceId);
  }
 }
};
document.addEventListener('change',event=>{
 const el=event.target;
 if(el.id==='article-file'){try{articleSelectFile(el.files?.[0]);}catch(error){modalError(error.message);}return;}
 if(el.id==='article-destination'){articleDestinationChanged();return;}
 if(el.id==='article-resolve'){
  const fulltext=$('#article-fulltext');fulltext.disabled=!el.checked;if(!el.checked)fulltext.checked=false;return;
 }
 if(el.id==='article-ref-filter'){
  articleUI.filter=el.value;articleUI.page=0;$('#article-reference-results').innerHTML=articleReferenceRowsHTML();
 }
});
document.addEventListener('input',event=>{
 const el=event.target;
 if(el.id==='article-title')el.dataset.edited='true';
 if(el.id==='article-ref-query'){
  articleUI.query=el.value;articleUI.page=0;$('#article-reference-results').innerHTML=articleReferenceRowsHTML();
 }
});
if(state.p||state.projects.length)render();
