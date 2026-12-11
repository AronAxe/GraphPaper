/* A readable, layered entrance to the saved graph. Browsing does not infer, run a job or edit the graph. */
'use strict';
const GM={pid:'',model:null,graph:null,sources:null,research:null,titles:null,view:'map',section:'layers',groupId:'',sourceId:'',nodeId:'',query:'',page:0,linksPage:0,crossPage:0,crossOpen:false,queryTimer:0,pathRequest:0,expanded:new Set(),editing:false,relations:false};
const GM_PAGE_SIZE=12;

function gmEnsure(){
 if(!state.p)return;
 const p=state.p,changed=GM.pid!==p.id;
 if(changed){
  GM.pathRequest++;
  clearTimeout(GM.queryTimer);Object.assign(GM,{pid:p.id,model:null,view:'map',section:'layers',groupId:'',sourceId:'',nodeId:'',query:'',page:0,linksPage:0,crossPage:0,crossOpen:false,expanded:new Set(),editing:false,relations:false});
 }
 if(!GM.model||GM.graph!==p.graph||GM.sources!==p.sources||GM.research!==p.research||GM.titles!==p.graph_topic_titles){
  GM.model=GraphMap.build(p);GM.graph=p.graph;GM.sources=p.sources;GM.research=p.research;GM.titles=p.graph_topic_titles;
  if(!GM.model.groups[GM.groupId])GM.groupId=GM.model.root;
  if(GM.sourceId&&!GM.model.sourceById[GM.sourceId])GM.sourceId='';
  if(GM.nodeId&&!GM.model.nodes[GM.nodeId])GM.nodeId='';
  if(GM.nodeId)GM.groupId=GM.model.nodeGroups[GM.nodeId]||GM.model.root;
  GM.expanded=new Set([...GM.expanded].filter(id=>GM.model.groups[id]));
  if(GM.nodeId&&GM.section==='topics')gmReveal(GM.groupId);
 }
}
function gmSnippet(text,limit=260){
 const value=String(text||'').replace(/\s+/g,' ').trim();
 if(value.length<=limit)return value;
 const cut=value.lastIndexOf(' ',limit);return value.slice(0,cut>limit*.6?cut:limit)+'…';
}
function gmAccent(id){let n=0;for(const c of String(id))n=(n*31+c.charCodeAt(0))>>>0;return ['#8cb9f2','#b9a2e3','#71c8c0','#d3b27e','#d69eb9','#8bb7c8'][n%6];}
function gmButton(label,action,id,cls=''){return btn(label,action,'',cls,id===undefined?'':`data-id="${esc(id)}"`);}
function gmModeBar(){
 const map=GM.view==='map';
 return `<div class="gm-modebar"><div class="gm-view-switch" role="group" aria-label="Graph presentation"><button data-action="gl-group" aria-pressed="${map&&GM.section==='layers'}">${icon('graph')}Layered graph</button><button data-action="gm-topics" aria-pressed="${map&&GM.section==='topics'}">${icon('branch')}Topic tree</button><button data-action="gm-sources" aria-pressed="${map&&GM.section==='sources'}">${icon('file')}Articles &amp; sources</button><button data-action="gm-connections" aria-pressed="${!map}">${icon('graph')}Link diagram</button></div>${map?`<label class="gm-search">${icon('search')}<input id="gm-search" type="search" aria-label="Search topics, ideas and sources" placeholder="Find a topic, source or idea" value="${esc(GM.query)}"></label>`:`<p>${GS.scopeIds?'Showing just the selected set. Return to the topic tree for the hierarchy.':'See which ideas already link together. Dragging only changes the view, not the research.'}</p><button class="button small ghost" data-action="gm-map">Return to where I was</button>${GS.scopeIds?gmButton('Show every link','gm-all-connections',undefined,'small ghost'):''}`}${btn('Project brief','brief','settings','small ghost')}</div>`;
}
function gmRefresh(preserveSearch=false){
 const input=preserveSearch?$('#gm-search'):null,focused=input===document.activeElement,start=input?.selectionStart,end=input?.selectionEnd,scroll=window.scrollY;
 gsViewRender();
 if(focused){const next=$('#gm-search');next?.focus({preventScroll:true});next?.setSelectionRange(start,end);window.scrollTo({top:scroll});}
}
function gmReveal(id){for(const group of GraphMap.path(GM.model,id).slice(1))GM.expanded.add(group.id);}
function gmFocus(action,id,scroll=false){
 const selector=`[data-action="${action}"]${id===undefined?'':`[data-id="${CSS.escape(id)}"]`}`;
 const control=$('#gm-main '+selector)||$(selector);
 control?.focus({preventScroll:true});
 if(scroll)control?.scrollIntoView({block:'nearest'});
}
function gmNavigate(fn,focus){
 gsGuard(()=>{
  clearTimeout(GM.queryTimer);GS.dirty=false;GM.editing=false;GM.relations=false;
  fn();GM.page=0;GM.linksPage=0;GM.crossPage=0;GM.crossOpen=false;GM.query='';
  state.node=GM.nodeId||null;state.edge=null;state.path=[];
  document.body.classList.remove('graph-expanded');gmRefresh();
  if(focus)focus();
 });
}
function gmOpenGroup(id,toggle=false){
 const group=GM.model.groups[id];if(!group)return;
 const closing=toggle&&GM.expanded.has(id);
 gmNavigate(()=>{
  if(closing){
   for(const g of [...GM.expanded])if(GraphMap.path(GM.model,g).some(parent=>parent.id===id))GM.expanded.delete(g);
  }else if(id===GM.model.root)GM.expanded.clear();
  else gmReveal(id);
  GM.section='topics';GM.groupId=closing?(group.parent||GM.model.root):id;GM.sourceId='';GM.nodeId='';GM.view='map';
 },()=>id===GM.model.root?$('.gm-tree-root')?.focus({preventScroll:true}):gmFocus('gm-open-group',id,!toggle));
}
function gmOpenNode(id,toggle=false){
 if(!GM.model.nodes[id])return;
 const origin=GM.section==='sources'&&!GM.query.trim()?GM.sourceId:'',closing=toggle&&GM.nodeId===id;
 gmNavigate(()=>{
  GM.nodeId=closing?'':id;GM.sourceId=origin;GM.section=origin?'sources':'topics';
  GM.groupId=GM.model.nodeGroups[id]||GM.model.root;if(!origin)gmReveal(GM.groupId);GM.view='map';
 },()=>{
  if(origin&&!closing){$('.gm-location')?.scrollIntoView({block:'nearest'});return;}
  gmFocus('gm-open-node',id,!toggle);
 });
}
function gmOpenSource(id){
 if(!GM.model.sourceById[id])return;
 gmNavigate(()=>{GM.section='sources';GM.sourceId=id;GM.nodeId='';GM.view='map';},()=>$('.gm-location')?.scrollIntoView({block:'nearest'}));
}
function gmOpenEdge(id){
 if(!state.p.graph.edges.some(e=>e.id===id))return;
 gsGuard(()=>{GS.dirty=false;GM.editing=true;state.node=null;state.edge=id;gmRefresh();$('#gs-edge-relation')?.focus();});
}
function gmSourceIds(node){return GM.model.nodeSources[node.id]||[];}
function gmPage(items,size=GM_PAGE_SIZE){const pages=Math.max(1,Math.ceil(items.length/size));GM.page=Math.max(0,Math.min(GM.page,pages-1));return {items:items.slice(GM.page*size,(GM.page+1)*size),pages,total:items.length,size};}
function gmPager(page,label){if(page.pages<=1)return '';return `<nav class="gm-pagination" aria-label="${esc(label)} pages">${gmButton('Previous','gm-prev',undefined,'small ghost').replace('<button ','<button '+(!GM.page?'disabled ':''))}<span class="gm-page-count">${GM.page+1} of ${page.pages} · ${page.total} ${esc(label)}</span>${gmButton('Next','gm-next',undefined,'small ghost').replace('<button ','<button '+(GM.page===page.pages-1?'disabled ':''))}</nav>`;}
function gmBreadcrumb(){
 let parts=[`<button data-action="gm-home">All topics</button>`];
 if(GM.section==='sources')parts=[`<button data-action="gm-sources">Articles &amp; sources</button>`];
 else for(const group of GraphMap.path(GM.model,GM.groupId).slice(1))parts.push(`<button data-action="gm-open-group" data-id="${esc(group.id)}">${esc(group.title)}</button>`);
 if(GM.sourceId)parts.push(GM.nodeId?`<button data-action="gm-open-source" data-id="${esc(GM.sourceId)}">${esc(GM.model.sourceById[GM.sourceId]?.title)}</button>`:`<span aria-current="page">${esc(GM.model.sourceById[GM.sourceId]?.title)}</span>`);
 if(GM.nodeId)parts.push(`<span aria-current="page">${esc(GM.model.nodes[GM.nodeId]?.label)}</span>`);
 const canBack=GM.nodeId||GM.sourceId||(GM.section==='topics'&&GM.groupId!==GM.model.root);
 if(!canBack)return '';
 return `<div class="gm-location">${canBack?btn('Back','gm-back','back','small ghost'):''}<nav class="gm-breadcrumb" aria-label="Research location">${parts.join('<span aria-hidden="true">/</span>')}</nav></div>`;
}
function gmGroupCard(group,depth){
 const isOpen=GM.expanded.has(group.id),count=group.children.length||group.leafIds.length;
 const unit=group.children.length?(count===1?'subtopic':'subtopics'):(count===1?'idea':'ideas');
 const controlId='gm-branch-'+group.id;
 const examples=group.keyIdeas.filter(label=>label!==group.title).slice(0,2);
 const description=examples.length?'Includes '+examples.join(' · '):group.descriptionKind==='note'?gmSnippet(group.description,180):'Expand to see the saved notes.';
 return `<li class="gm-group-card gm-branch ${isOpen?'is-open':''}" data-group-id="${esc(group.id)}" style="--gm-accent:${gmAccent(group.id)}">
  <h3><button type="button" class="gm-branch-toggle" data-action="gm-open-group" data-toggle="true" data-id="${esc(group.id)}" aria-expanded="${isOpen}" aria-controls="${esc(controlId)}">
   <span class="gm-branch-chevron">${icon('chevron')}</span><span class="gm-branch-name">${esc(group.title)}</span><span class="gm-branch-count">${isOpen?'Collapse':'Expand '+fmt(count)+' '+unit}</span>
  </button></h3><p class="gm-card-description">${esc(description)}</p>
  <div id="${esc(controlId)}" ${isOpen?'':'hidden'} class="gm-branch-body">${isOpen?`<div class="gm-branch-actions">${gwUse('group',group.id)}${btn('See links in this topic','gm-scope','graph','small ghost',`data-id="${esc(group.id)}"`)}${busy()?'':gmButton('Rename topic','gm-rename',group.id,'small ghost')}</div>${gmTree(group,depth+1)}${GM.groupId===group.id?gmGroupConnections(group):''}`:''}</div>
 </li>`;
}
function gmTree(group,depth=0){
 if(group.children.length)return `<ul class="gm-branches" data-depth="${depth}">${group.children.map(id=>gmGroupCard(GM.model.groups[id],depth)).join('')}</ul>`;
 return `<ul class="gm-leaves" data-depth="${depth}">${group.leafIds.map(id=>{
  const node=GM.model.nodes[id],open=GM.nodeId===id;
  const controlId='gm-idea-'+id;
  return `<li class="gm-node-card gm-leaf" data-node-id="${esc(id)}"><h4><button type="button" class="gm-branch-toggle" data-action="gm-open-node" data-toggle="true" data-id="${esc(id)}" aria-expanded="${open}" aria-controls="${esc(controlId)}"><span class="gm-branch-chevron">${icon('chevron')}</span><span class="gm-branch-name">${esc(node.label)}</span><span class="gm-branch-count">${open?'Close note':'Read note'}</span></button></h4>${!open&&node.description?`<p class="gm-card-description">${esc(gmSnippet(node.description,190))}</p>`:''}<div id="${esc(controlId)}" ${open?'':'hidden'}>${open?gmNodeContent():''}</div></li>`;
 }).join('')}</ul>`;
}
function gmNodeCard(node){
 const type=GS_TYPES[GraphMath.kind(node.kind)],sourceIds=gmSourceIds(node);
 return `<article class="gm-card gm-node-card" style="--gm-accent:${type.color}" data-node-id="${esc(node.id)}"><div class="gm-card-top"><span class="gm-kind">${esc(type.name)}</span><span>${sourceIds.length?`${sourceIds.length} linked source${sourceIds.length===1?'':'s'}`:esc(node.status||'Idea')}</span></div><h3><button data-action="gm-open-node" data-id="${esc(node.id)}">${esc(node.label)}</button></h3><p class="gm-card-description">${esc(gmSnippet(node.description)||'No notes have been saved for this idea yet. Open it to inspect connections or add a description.')}</p><div class="gm-card-bottom"><span>Read notes and connections</span><button class="gm-open" data-action="gm-open-node" data-id="${esc(node.id)}">Open idea ${icon('chevron')}</button></div></article>`;
}
function gmSourceLabel(source){return {abstract:'Abstract',publisher:'From the publisher',excerpt:'Source excerpt'}[source.descriptionKind]||'No reliable preview';}
function gmSourceCard(source){
 return `<article class="gm-card gm-source-card" data-source-id="${esc(source.id)}" style="--gm-accent:#8cb9f2"><div class="gm-card-top"><span class="gm-kind">${icon('file')}Source</span><span>${source.enabled===false?'Excluded from extraction':`${source.nodeIds.length} linked ideas`}</span></div><h3><button data-action="gm-open-source" data-id="${esc(source.id)}">${esc(source.title)}</button></h3><p class="gm-byline">${esc([source.author,source.published].filter(Boolean).join(' · ')||'Author and date not recorded')}</p><span class="gm-note-origin">${gmSourceLabel(source)}</span><p class="gm-card-description gm-source-preview">${esc(source.descriptionKind==='abstract'?gmSnippet(source.description,420):source.description||'Open the source to read the original. GraphPaper did not identify a clean preview in the saved text.')}</p><div class="gm-card-bottom"><span>${esc(source.role||'evidence')}</span><button class="gm-open" data-action="gm-open-source" data-id="${esc(source.id)}">Read details ${icon('chevron')}</button></div></article>`;
}
function gmEmpty(title,description,action=''){return `<div class="gm-empty">${icon('book')}<h3>${esc(title)}</h3><p>${esc(description)}</p>${action}</div>`;}
function gmGroupConnections(group){
 const links=GraphMap.connections(GM.model,group.id);if(!links.length)return '';
 const size=8,pages=Math.ceil(links.length/size);GM.crossPage=Math.max(0,Math.min(GM.crossPage,pages-1));
 return `<details id="gm-cross-links" class="gm-cross-links" ${GM.crossOpen?'open':''}><summary>${icon('branch')} Connections to other groups <span>${links.length}</span></summary><p>Open a group to read the notes at the other end of its links.</p><div class="gm-related-groups">${links.slice(GM.crossPage*size,(GM.crossPage+1)*size).map(link=>`<div><button data-action="gm-open-group" data-id="${esc(link.groupId)}">${esc(link.title)}</button><span>${link.count} relationship${link.count===1?'':'s'}</span></div>`).join('')}</div>${pages>1?`<nav class="gm-pagination" aria-label="Related group pages">${gmButton('Previous groups','gm-cross-prev',undefined,'small ghost').replace('<button ','<button '+(!GM.crossPage?'disabled ':''))}<span>${GM.crossPage+1} of ${pages} · ${links.length} groups</span>${gmButton('Next groups','gm-cross-next',undefined,'small ghost').replace('<button ','<button '+(GM.crossPage===pages-1?'disabled ':''))}</nav>`:''}</details>`;
}
function gmGroupContent(){
 const root=GM.model.groups[GM.model.root];
 if(!root.nodeIds.length)return gmEmpty('There are no ideas in this graph yet.','Add sources and build a graph, or add your first idea.',btn('Add an idea','gs-add-node','plus','small')+btn('Open sources','tab','file','small','data-tab="sources"'));
 const topicCount=root.children.length;
 const p=state.p,a=selectedAngle(),direction=a?.motif===GW_MOTIF?a.thesis:p.brief.thesis||p.brief.direction;
 return `<section class="gm-topics-tree" aria-labelledby="gm-tree-title"><header class="gm-tree-root" tabindex="-1">
  <div class="gm-tree-stem">${icon('branch')}</div><div><h2 id="gm-tree-title">${esc(p.title)}</h2><p>${esc(direction?gmSnippet(direction,210):topicCount?'Expand a topic to read its subtopics and notes.':'Open a note to read it and find its sources.')}</p></div><span class="gm-total">${topicCount?fmt(topicCount)+' topics · ':''}${fmt(root.nodeIds.length)} ideas</span>
 </header>${gmTree(root)}</section>`;
}
function gmSourcesContent(){
 const page=gmPage(GM.model.sources);
 return `<header class="gm-content-head"><div><span class="gm-eyebrow">YOUR MATERIAL</span><h2>Articles &amp; sources</h2><p>Full titles, source text and linked ideas. Read what a source is about before opening its connections.</p></div><span class="gm-total">${GM.model.sources.length} sources</span></header>${page.total?`<div class="gm-card-grid">${page.items.map(gmSourceCard).join('')}</div>${gmPager(page,'sources')}`:gmEmpty('No source files are attached.','Imported graph ideas are still available under Topics. Add a source when you want to connect them to original material.',btn('Open sources','tab','file','small','data-tab="sources"'))}`;
}
function gmSourceContent(){
 const source=GM.model.sourceById[GM.sourceId],nodes=source.nodeIds.map(id=>GM.model.nodes[id]).filter(Boolean),page=gmPage(nodes);
 return `<article id="gm-source-detail" class="gm-reading"><span class="gm-eyebrow">SOURCE</span><h2>${esc(source.title)}</h2><p class="gm-byline">${esc([source.author,source.published].filter(Boolean).join(' · ')||'Author and date not recorded')}</p><div class="gm-reading-actions">${gwUse('source',source.id)+gmButton('Read stored source','gm-read-source',source.id,'small')}${nodes.length?btn('View these connections','gm-scope','graph','small ghost'):''}</div><section class="gm-reading-notes"><h3>${gmSourceLabel(source)}</h3><p class="gm-source-description">${esc(source.description||'Open the stored source to read the original. A separate, reliable preview wasn’t available.')}</p>${source.descriptionKind==='excerpt'?'<p class="gm-excerpt-note">This is an excerpt from the saved source. Read source opens the complete stored text.</p>':''}</section><h3 class="gm-section-title">Ideas linked to this source <span>${nodes.length}</span></h3>${nodes.length?`<div class="gm-card-grid">${page.items.map(gmNodeCard).join('')}</div>${gmPager(page,'ideas')}`:'<p class="gm-empty-inline">No graph ideas currently point to this source. Its text is still available above.</p>'}</article>`;
}
function gmRelations(node){
 const edges=GM.model.incident[node.id],pages=Math.max(1,Math.ceil(edges.length/GM_PAGE_SIZE));GM.linksPage=Math.min(GM.linksPage,pages-1);
 return `<details class="gm-node-relations" id="gm-node-relations" ${GM.relations?'open':''}><summary>Show saved links (${edges.length})</summary><p class="gm-link-explainer">Read what connects this note to another, then follow the note to inspect its evidence.</p>${edges.length?`<div class="gm-relation-list">${edges.slice(GM.linksPage*GM_PAGE_SIZE,(GM.linksPage+1)*GM_PAGE_SIZE).map(edge=>{const target=GM.model.nodes[edge.source===node.id?edge.target:edge.source],type=gsEdgeStyle(edge.relation);return `<article class="gm-relation-row"><div><span class="gm-relation-kind" style="--gm-relation:${type.color}">${esc(edge.relation.replaceAll('_',' '))} ${edge.source===node.id?'→':'←'}</span><button class="gm-related-title" data-action="gm-open-node" data-id="${esc(target.id)}">${esc(target.label)}</button>${edge.description?`<p>${esc(gmSnippet(edge.description,300))}</p>`:''}</div>${gmButton('Inspect link','gm-open-edge',edge.id,'small ghost')}</article>`;}).join('')}</div>${pages>1?`<nav class="gm-pagination" aria-label="Connection pages">${gmButton('Previous links','gm-links-prev',undefined,'small ghost').replace('<button ','<button '+(!GM.linksPage?'disabled ':''))}<span>${GM.linksPage+1} of ${pages} · ${edges.length} relationships</span>${gmButton('Next links','gm-links-next',undefined,'small ghost').replace('<button ','<button '+(GM.linksPage===pages-1?'disabled ':''))}</nav>`:''}`:'<p class="gm-empty-inline">No connections are saved for this idea.</p>'}</details>`;
}
function gmNodeContent(){
 const node=GM.model.nodes[GM.nodeId],sourceIds=gmSourceIds(node),type=GS_TYPES[GraphMath.kind(node.kind)];
 const direct=new Set([...(node.source_ids||[]),...(node.evidence||[]).map(ev=>ev.source_id)]);
 const documentNode=['source','document','article','paper','manuscript'].includes(node.kind)&&direct.size===1;
 const article=documentNode?GM.model.sourceById[[...direct][0]]:null;
 const exact=(node.evidence||[]).filter(ev=>ev.verified);
 const description=article?.description||node.description;
 const sourceRow=id=>{const s=GM.model.sourceById[id];if(!s)return esc(id);return gmButton(s.title,'gm-open-source',id,'small ghost');};
 const extracts=exact.map(ev=>`<blockquote><p>${esc(ev.quote)}</p><footer>${btn('Read passage in '+(GM.model.sourceById[ev.source_id]?.title||ev.source_id),'gm-read-passage','file','small ghost',`data-id="${esc(node.id)}" data-index="${node.evidence.indexOf(ev)}"`)}</footer></blockquote>`).join('');
 const primarySource=sourceIds.find(id=>direct.has(id))||sourceIds[0];
 return `<article id="gm-node-detail" class="gm-reading"><span class="gm-eyebrow" style="color:${type.color}">${esc(article?'Source':node.reading_role||type.name)}</span><h2>${esc(article?.title||node.label)}</h2>
 ${article?.author?`<p class="gm-byline">${esc(article.author)}</p>`:''}
 ${description?`<p class="gm-detail-description">${esc(description)}</p>`:`<p class="gm-detail-description">${exact.length?'The saved passage is shown below.':primarySource?'This note links to source material. Open the source below or preview clearer wording.':'This note has no explanation or source attached yet.'}</p>`}
 <div class="gm-reading-actions">${gwUse('node',node.id)}${article?gmButton('Read full source','gm-read-source',article.id,'small'):gwWordingButton(node)}${gmButton('Edit saved note','gm-edit-node',node.id,'small ghost')}${btn('Show direct links in diagram','gm-scope','graph','small ghost')}</div>
 ${exact.length?`<section class="gm-origin"><h3>Supporting passage</h3>${extracts}</section>`:''}
 ${sourceIds.length?`<section class="gm-origin"><h3 class="gm-section-title">Sources</h3>${sourceIds.map(id=>`<div>${sourceRow(id)}<small>${direct.has(id)?'Linked to this note':'Linked through a relationship'}</small></div>`).join('')}</section>`:''}
 ${(node.evidence||[]).some(ev=>!ev.verified)?'<p class="hint">Some saved quotations could not be matched to the source text.</p>':''}${gmRelations(node)}</article>`;
}
function gmSearchContent(){
 const matches=GraphMap.search(GM.model,GM.query),page=gmPage(matches);
 return `<header class="gm-content-head"><div><span class="gm-eyebrow">SEARCH</span><h2>${matches.length} result${matches.length===1?'':'s'} for “${esc(GM.query)}”</h2><p>Searching all topics, ideas and sources, including items in unopened groups.</p></div>${gmButton('Clear search','gm-clear-search',undefined,'small ghost')}</header>${matches.length?`<div class="gm-search-results">${page.items.map(item=>`<article class="gm-search-result"><span class="gm-eyebrow">${item.type==='source'?'SOURCE':item.type==='group'?'TOPIC GROUP':'IDEA'}</span><h3><button data-action="${item.type==='source'?'gm-open-source':item.type==='group'?'gm-open-group':'gm-open-node'}" data-id="${esc(item.id)}">${esc(item.title)}</button></h3><p>${esc(gmSnippet(item.description,340)||'Open this item to inspect its available details.')}</p></article>`).join('')}</div>${gmPager(page,'results')}`:gmEmpty('No matching material.','Try a shorter phrase or search for a word from a title or description.')}`;
}
function gmMapHTML(){
 const inspecting=GM.editing&&!!(state.node||state.edge),main=GM.query.trim()?gmSearchContent():GM.section==='layers'?glHTML():GM.section==='topics'?gmGroupContent():GM.nodeId?gmNodeContent():GM.sourceId?gmSourceContent():gmSourcesContent();
 const disabled=busy()?'disabled':'';
 const tools=`<details class="gm-tools"><summary>Graph editing &amp; link tools</summary><div class="gm-tool-list">
  <div>${btn('Add idea','gs-add-node','plus','small ghost',disabled)}<p>Save a new note in the graph.</p></div>
  <div>${btn('Add a relationship','gs-add-edge','branch','small ghost',GM.model.counts.nodes<2||busy()?'disabled':'')}<p>Record a link between two ideas. This changes the graph, not the draft.</p></div>
  <div>${btn('Trace existing links','find-path','branch','small ghost',GM.model.counts.nodes<2?'disabled':'')}<p>Check whether two ideas already have a chain of saved links between them.</p></div>
  <div>${btn('Undo graph edit','gs-undo','refresh','small ghost',!GS.canUndo||busy()?'disabled':'')}<p>Restore the previous saved graph edit.</p></div>
  <div>${btn('Import graph','import-graph','upload','small ghost',disabled)}<p>Load graph data from a JSON file.</p></div>
  <div>${btn('Rebuild graph','run-graph','refresh','small ghost',disabled)}<p>Run extraction again from your enabled sources.</p></div>
 </div></details>`;
 return `${gmModeBar()}<section id="graph-map" data-map-view="${GM.section}" aria-label="Research graph and writing workflow">${gwPanel()}
  ${GM.section==='layers'?'':gmBreadcrumb()}<div class="gm-workspace ${inspecting?'gm-has-inspector':''}"><section id="gm-main" class="gm-main">${main}</section>${inspecting?`<div class="gm-edit-pane">${btn('Done editing','gm-close-editor','check','small ghost')}${directionHTML()}</div>`:''}</div>
  <footer class="gm-footer">${GM.model.counts.nodes?btn(state.p.note_suggestions?.length?'Compare suggested note wording':'Improve note wording','gw-word-all','pen','small',disabled):''}<span>${fmt(GM.model.counts.nodes)} ideas · ${fmt(GM.model.counts.edges)} relationships · ${fmt(GM.model.counts.sources)} sources</span><div>${tools}</div></footer></section>`;
}
const gmPreviousGraphHTML=graphHTML;
function gmDiagramHelp(){
 return '<details class="gm-diagram-help"><summary>What the diagram controls do</summary><dl>'+
  '<dt>Read an idea or its links</dt><dd>Select an idea to read its saved note. Select a line to inspect how two ideas are linked. Direct neighbors hides everything that is not linked to the selected idea.</dd>'+
  '<dt>Move the diagram</dt><dd>In 3D, drag the background to rotate. In 2D, drag to pan. Scroll to zoom. Fit graph brings the visible ideas back into view. These controls do not edit the notes.</dd>'+
  '<dt>Change the research</dt><dd>Add idea saves a new note. Add a relationship saves a link. Trace existing links only reads the graph. Use the writing steps above to make an outline or draft.</dd>'+
  '</dl></details>';
}
graphHTML=function(){gsEnsure();gmEnsure();return GM.view==='connections'?gmModeBar()+gwPanel()+gmDiagramHelp()+gmPreviousGraphHTML():gmMapHTML();};

function gmShowConnections(scoped,groupId){
 gsGuard(()=>{
  GM.view='connections';GS.scopeIds=null;state.search='';state.path=[];GS.view.kind='';GS.view.relation='';GS.view.hops=0;GS.view.fit=true;GS.centerOn=null;
  if(scoped&&!groupId&&GM.nodeId){state.node=GM.nodeId;state.edge=null;GS.view.hops=1;GS.centerOn=GM.nodeId;}
  else{state.node=null;state.edge=null;if(scoped){const ids=groupId?GM.model.groups[groupId]?.nodeIds:GM.sourceId?GM.model.sourceById[GM.sourceId].nodeIds:GM.model.groups[GM.groupId].nodeIds;GS.scopeIds=ids?[...ids]:null;}}
  GS.dirty=false;gmRefresh();
 });
}
function gmPathConnections(ids){
 gsEnsure();gmEnsure();state.path=ids.filter(id=>GM.model.nodes[id]);state.node=null;state.edge=null;state.search='';
 GM.view='connections';GS.scopeIds=[...new Set(state.path)];GS.view.kind='';GS.view.relation='';GS.view.hops=0;GS.view.fit=true;GS.centerOn=null;GS.dirty=false;gmRefresh();
}
const gmPreviousAction=handleAction;
handleAction=async function(el){
 const action=el.dataset.action;
 if(state.p&&state.tab==='graph'&&(action==='gl-group'||action==='gl-node')){
  gmEnsure();const m=GM.model;
  if(action==='gl-group')glOpen(el.dataset.id||m.root);
  else if(m.nodes[el.dataset.id])glOpen(m.nodeGroups[el.dataset.id],el.dataset.id);
  return;
 }
 if(state.p&&GS.dirty&&['find-path','angle-graph','gm-read-source','source','evidence','import-graph'].includes(action)){gsGuard(()=>handleAction(el).catch(error=>toast(error.message,true)));return;}
 if(state.p&&action==='find-path'){
  if(state.p.graph.nodes.length<2){toast('Add at least two ideas before tracing links.');return;}
  const options=state.p.graph.nodes.slice().sort((a,b)=>a.label.localeCompare(b.label));
  const select=(id,label,pick)=>`<label for="${id}">${label}</label><select id="${id}">${options.map(n=>`<option value="${esc(n.id)}" ${n.id===pick?'selected':''}>${esc(n.label)}</option>`).join('')}</select>`;
  const first=state.node||options[0].id,second=options.find(n=>n.id!==first).id;
  showModal('Trace existing links','Pick two ideas. GraphPaper checks for a chain of links already saved between them.',`<div class="stack">${select('path-a','First idea',first)}${select('path-b','Second idea',second)}<p class="hint">A path can help you find related notes. It doesn’t create a link, establish a fact or draft an article.</p></div>`,btn('Check for a path','get-path','branch','primary'),true);
  return;
 }
 if(state.p&&action==='get-path'){
  const a=$('#path-a')?.value,b=$('#path-b')?.value;if(!a||!b)return;
  if(a===b){modalError('Choose two different ideas.');return;}
  const run=async()=>{
   gmEnsure();const pid=state.p.id,request=++GM.pathRequest,modal=$('#path-a')?.closest('.modal');
   const result=await api('/projects/'+pid+'/graph/path?a='+encodeURIComponent(a)+'&b='+encodeURIComponent(b));
   if(state.p?.id!==pid||GM.pathRequest!==request||state.tab!=='graph'||!modal?.isConnected)return;
   if(!result.path.length){modalError('No chain of saved links connects those two ideas. You can add both notes to your article and look for another angle.');return;}
   const chain=GraphMap.trace(GM.model,result.path);
   showModal('Saved links between the ideas',`${chain.length} ${chain.length===1?'step':'steps'} through the graph. The labels describe the saved links, not verified evidence.`,`<ol class="gm-path-chain">${chain.map(step=>`<li><strong>${esc(step.first)}</strong>${step.links.slice(0,4).map(link=>`<p>${link.forward?'→':'←'} ${esc(link.relation.replaceAll('_',' '))} <small>${esc(link.status)}</small>${link.description?`<span> · ${esc(link.description)}</span>`:''}</p>`).join('')}<strong>${esc(step.second)}</strong></li>`).join('')}</ol>`,
    btn('Back to ideas','close-modal','','small ghost')+btn('See this path in the diagram','gm-path-diagram','graph','small'),true);
   GM.pathIds=result.path;
  };
  if(GS.dirty){gsGuard(()=>run().catch(error=>toast(error.message,true)));return;}await run();return;
 }
 if(!state.p||state.tab!=='graph'||!action.startsWith('gm-')){
  if(state.p&&state.tab==='graph'&&GM.view==='map'){
   if(action==='gs-select-edge'){gmOpenEdge(el.dataset.id);return;}
   if(action==='gs-deselect'){gsGuard(()=>{GS.dirty=false;state.node=null;state.edge=null;gmRefresh();});return;}
   if(action==='gs-focus-here'){GM.nodeId=state.node||GM.nodeId;gmShowConnections(true);return;}
   if(action==='gs-connect-from'){gsConnectDialog(state.node);return;}
  }
  const result=await gmPreviousAction(el);
  if(state.p&&state.tab==='graph'){
   if(action==='angle-graph')gmPathConnections(state.path);
   else if(action==='gs-create-node'&&state.node){gmEnsure();GM.nodeId=state.node;GM.sourceId='';GM.section='topics';GM.groupId=GM.model.nodeGroups[state.node]||GM.model.root;gmReveal(GM.groupId);gmRefresh();}
  }
  return result;
 }
 gmEnsure();
 if(action==='gm-home'||action==='gm-topics'){gmOpenGroup(GM.model.root);return;}
 if(action==='gm-open-group'&&GM.section==='layers'){glOpen(el.dataset.id);return;}
 if(action==='gm-open-group'){gmOpenGroup(el.dataset.id,el.dataset.toggle==='true');return;}
 if(action==='gm-open-node'&&GM.section==='layers'){glOpen(GM.model.nodeGroups[el.dataset.id],el.dataset.id);return;}
 if(action==='gm-open-node'){gmOpenNode(el.dataset.id,el.dataset.toggle==='true');return;}
 if(action==='gm-open-source'){gmOpenSource(el.dataset.id);return;}
 if(action==='gm-open-edge'){gmOpenEdge(el.dataset.id);return;}
 if(action==='gm-sources'){gmNavigate(()=>{GM.section='sources';GM.sourceId='';GM.nodeId='';GM.view='map';});return;}
 if(action==='gm-back'){
  if(GM.nodeId){if(GM.sourceId)gmOpenSource(GM.sourceId);else gmOpenNode(GM.nodeId,true);return;}
  if(GM.sourceId){gmNavigate(()=>{GM.sourceId='';GM.nodeId='';GM.section='sources';});return;}
  gmOpenGroup(GM.groupId,true);return;
 }
 if(action==='gm-map'){
  gsGuard(()=>{GS.dirty=false;GM.view='map';if(state.node&&GM.model.nodes[state.node]){GM.nodeId=state.node;GM.groupId=GM.model.nodeGroups[state.node]||GM.model.root;if(!GM.sourceId){GM.section='topics';gmReveal(GM.groupId);}}else if(!GM.nodeId)state.edge=null;document.body.classList.remove('graph-expanded');gmRefresh();});return;
 }
 if(action==='gm-connections'||action==='gm-all-connections'){gmShowConnections(false);return;}
 if(action==='gm-scope'){gmShowConnections(true,el.dataset.id);return;}
 if(action==='gm-rename'){
  const group=GM.model.groups[el.dataset.id];if(!group?.parent||!editable())return;
  gsGuard(()=>showModal('Rename this topic','Give this branch a name that will help you find it later. Notes and sources stay as they are.',
    `<label for="gm-topic-name">Topic name</label><input id="gm-topic-name" maxlength="160" value="${esc(group.title.slice(0,160))}">`,
    (group.suggestedTitle?gmButton('Use suggested name','gm-reset-name',group.id,'small ghost'):'')+gmButton('Save topic name','gm-save-name',group.id,'primary')));
  return;
 }
 if(action==='gm-save-name'||action==='gm-reset-name'){
  if(!editable())return;
  const id=el.dataset.id,group=GM.model.groups[id],name=$('#gm-topic-name')?.value.trim();
  if(!group?.parent)return;
  const names={...state.p.graph_topic_titles};
  if(action==='gm-reset-name')delete names[id];
  else{if(!name){modalError('Enter a topic name first.');return;}names[id]=name;}
  const pid=state.p.id;el.disabled=true;
  try{queueSave({graph_topic_titles:names});await flush();if(state.p?.id===pid){closeModal();gmRefresh();gmFocus('gm-open-group',id);}}
  catch(error){modalError(error.message);}
  finally{if(el.isConnected)el.disabled=false;}
  return;
 }
 if(action==='gm-path-diagram'){closeModal();gmPathConnections(GM.pathIds||[]);return;}
 if(action==='gm-close-editor'){gsGuard(()=>{GS.dirty=false;GM.editing=false;state.edge=null;state.node=GM.nodeId||null;gmRefresh();});return;}
 if(action==='gm-read-source'){await sourceDialog(el.dataset.id);return;}
 if(action==='gm-read-passage'){const ev=GM.model.nodes[el.dataset.id]?.evidence?.[Number(el.dataset.index)];if(ev)sourceDialog(ev.source_id,ev);return;}
 if(action==='gm-edit-node'){gsGuard(()=>{GS.dirty=false;GM.editing=true;state.node=el.dataset.id;state.edge=null;gmRefresh();$('#gs-label')?.focus();$('.gs-inspector')?.scrollIntoView({block:'nearest'});});return;}
 if(action==='gm-clear-search'){GM.query='';GM.page=0;gmRefresh();$('#gm-search')?.focus();return;}
 if(action==='gm-next'||action==='gm-prev'){GM.page=Math.max(0,GM.page+(action==='gm-next'?1:-1));gmRefresh();$('#gm-main')?.scrollIntoView({block:'start'});return;}
 if(action==='gm-links-next'||action==='gm-links-prev'){GM.linksPage=Math.max(0,GM.linksPage+(action==='gm-links-next'?1:-1));GM.relations=true;gmRefresh();$('.gm-node-relations')?.scrollIntoView({block:'start'});}
 if(action==='gm-cross-next'||action==='gm-cross-prev'){GM.crossPage=Math.max(0,GM.crossPage+(action==='gm-cross-next'?1:-1));GM.crossOpen=true;gmRefresh();$('.gm-cross-links')?.scrollIntoView({block:'start'});}
};
document.addEventListener('input',event=>{
 if(event.target.id!=='gm-search')return;
 GM.query=event.target.value;GM.page=0;clearTimeout(GM.queryTimer);
 GM.queryTimer=setTimeout(()=>{if(state.p?.id===GM.pid&&state.tab==='graph'&&GM.view==='map')gmRefresh(true);},160);
});
document.addEventListener('graphpaper-project-saved',()=>{if(state.p&&state.tab==='graph'&&GM.view==='map')gmRefresh(true);});
document.addEventListener('toggle',event=>{if(event.target.id==='gm-cross-links'&&event.target.isConnected)GM.crossOpen=event.target.open;if(event.target.id==='gm-node-relations'&&event.target.isConnected)GM.relations=event.target.open;},true);
const gmPreviousRender=render;
render=function(){gmPreviousRender();const graph=!!state.p&&state.tab==='graph';document.body.classList.toggle('graph-workspace',graph);document.body.classList.toggle('map-workspace',graph&&GM.view==='map');if(graph){const bar=$('.gm-modebar');const mode=$('.workspace-head [data-action="writing-mode"]');if(bar&&mode){mode.classList.add('gm-mode-setting');bar.append(mode);}}glAfterRender();};
if(state.p||state.projects.length)render();
