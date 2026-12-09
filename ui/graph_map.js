/* A readable, layered entrance to the saved graph. No inference or data writes. */
'use strict';
const GM={pid:'',model:null,graph:null,sources:null,research:null,view:'map',section:'topics',groupId:'',sourceId:'',nodeId:'',query:'',page:0,linksPage:0,crossPage:0,crossOpen:false,queryTimer:0,pathRequest:0};
const GM_PAGE_SIZE=12;

function gmEnsure(){
 if(!state.p)return;
 const p=state.p,changed=GM.pid!==p.id;
 if(changed){
  GM.pathRequest++;
  clearTimeout(GM.queryTimer);Object.assign(GM,{pid:p.id,model:null,view:'map',section:'topics',groupId:'',sourceId:'',nodeId:'',query:'',page:0,linksPage:0,crossPage:0,crossOpen:false});
 }
 if(!GM.model||GM.graph!==p.graph||GM.sources!==p.sources||GM.research!==p.research){
  GM.model=GraphMap.build(p);GM.graph=p.graph;GM.sources=p.sources;GM.research=p.research;
  if(!GM.model.groups[GM.groupId])GM.groupId=GM.model.root;
  if(GM.sourceId&&!GM.model.sourceById[GM.sourceId])GM.sourceId='';
  if(GM.nodeId&&!GM.model.nodes[GM.nodeId])GM.nodeId='';
  if(GM.nodeId)GM.groupId=GM.model.nodeGroups[GM.nodeId]||GM.model.root;
 }
}
function gmSnippet(text,limit=260){
 const value=String(text||'').replace(/\s+/g,' ').trim();
 if(value.length<=limit)return value;
 const cut=value.lastIndexOf(' ',limit);return value.slice(0,cut>limit*.6?cut:limit)+'…';
}
function gmAccent(id){let n=0;for(const c of String(id))n=(n*31+c.charCodeAt(0))>>>0;return ['#8cb9f2','#b9a2e3','#71c8c0','#d3b27e','#d69eb9','#8bb7c8'][n%6];}
function gmButton(label,action,id,cls=''){return btn(label,action,'',cls,id===undefined?'':`data-id="${esc(id)}"`);}
function gmModeBar(){return `<div class="gm-modebar"><div class="gm-view-switch" role="group" aria-label="Graph presentation"><button data-action="gm-map" aria-pressed="${GM.view==='map'}">${icon('list')}Map</button><button data-action="gm-connections" aria-pressed="${GM.view==='connections'}">${icon('graph')}Connections</button></div><p>${GM.view==='map'?'A few groups first. Open one to read its ideas.':GS.scopeIds?'A focused set of ideas · return to Map for the overview.':'Interactive 2D / 3D view · Map brings back the organised overview.'}</p>${GM.view==='connections'&&GS.scopeIds?gmButton('Show full graph','gm-all-connections',undefined,'small ghost'):''}</div>`;}
function gmRefresh(preserveSearch=false){
 const input=preserveSearch?$('#gm-search'):null,focused=input===document.activeElement,start=input?.selectionStart,end=input?.selectionEnd,scroll=window.scrollY;
 gsViewRender();
 if(focused){const next=$('#gm-search');next?.focus({preventScroll:true});next?.setSelectionRange(start,end);window.scrollTo({top:scroll});}
}
function gmNavigate(fn){gsGuard(()=>{clearTimeout(GM.queryTimer);GS.dirty=false;fn();GM.page=0;GM.linksPage=0;GM.crossPage=0;GM.crossOpen=false;GM.query='';state.node=GM.nodeId||null;state.edge=null;state.path=[];document.body.classList.remove('graph-expanded');gmRefresh();$('.gm-location')?.scrollIntoView({block:'start'});});}
function gmOpenGroup(id){gmNavigate(()=>{GM.section='topics';GM.groupId=GM.model.groups[id]?id:GM.model.root;GM.sourceId='';GM.nodeId='';GM.view='map';});}
function gmOpenNode(id){if(!GM.model.nodes[id])return;const origin=GM.section==='sources'&&!GM.query.trim()?GM.sourceId:'';gmNavigate(()=>{GM.nodeId=id;GM.sourceId=origin;GM.section=origin?'sources':'topics';GM.groupId=GM.model.nodeGroups[id]||GM.model.root;GM.view='map';});}
function gmOpenSource(id){if(!GM.model.sourceById[id])return;gmNavigate(()=>{GM.section='sources';GM.sourceId=id;GM.nodeId='';GM.view='map';});}
function gmOpenEdge(id){if(!state.p.graph.edges.some(e=>e.id===id))return;gsGuard(()=>{GS.dirty=false;state.node=null;state.edge=id;gmRefresh();});}
function gmSourceIds(node){return GM.model.nodeSources[node.id]||[];}
function gmPage(items,size=GM_PAGE_SIZE){const pages=Math.max(1,Math.ceil(items.length/size));GM.page=Math.max(0,Math.min(GM.page,pages-1));return {items:items.slice(GM.page*size,(GM.page+1)*size),pages,total:items.length,size};}
function gmPager(page,label){if(page.pages<=1)return '';return `<nav class="gm-pagination" aria-label="${esc(label)} pages">${gmButton('Previous','gm-prev',undefined,'small ghost').replace('<button ','<button '+(!GM.page?'disabled ':''))}<span class="gm-page-count">${GM.page+1} of ${page.pages} · ${page.total} ${esc(label)}</span>${gmButton('Next','gm-next',undefined,'small ghost').replace('<button ','<button '+(GM.page===page.pages-1?'disabled ':''))}</nav>`;}
function gmArticleBrief(){
 const p=state.p,angle=selectedAngle(),thesis=p.brief.thesis||angle?.thesis||'',direction=p.brief.direction||'';
 const title=`<div class="gm-brief-title"><span class="gm-eyebrow">YOUR ARTICLE</span><strong>${esc(p.title)}</strong></div>`;
 if(!thesis&&!direction)return `<section class="gm-article-brief gm-brief-empty"><div>${title}</div>${btn('Set direction','brief','pen','small ghost')}</section>`;
 const main=thesis||direction,preview=gmSnippet(main,180),extra=!!(thesis&&direction&&direction!==thesis),long=preview!==String(main).replace(/\s+/g,' ').trim();
 return `<section class="gm-article-brief"><div>${title}<p class="gm-brief-preview">${esc(preview)}</p>${long||extra?`<details class="gm-brief-details"><summary>Full writing direction</summary>${thesis?`<p><b>Thesis</b>${esc(thesis)}</p>`:''}${direction&&direction!==thesis?`<p><b>Direction</b>${esc(direction)}</p>`:''}</details>`:''}</div>${btn('Edit direction','brief','pen','small ghost')}</section>`;
}
function gmBreadcrumb(){
 let parts=[`<button data-action="gm-home">All topics</button>`];
 if(GM.section==='sources')parts=[`<button data-action="gm-sources">Articles &amp; sources</button>`];
 else for(const group of GraphMap.path(GM.model,GM.groupId).slice(1))parts.push(`<button data-action="gm-open-group" data-id="${esc(group.id)}">${esc(group.title)}</button>`);
 if(GM.sourceId)parts.push(GM.nodeId?`<button data-action="gm-open-source" data-id="${esc(GM.sourceId)}">${esc(GM.model.sourceById[GM.sourceId]?.title)}</button>`:`<span aria-current="page">${esc(GM.model.sourceById[GM.sourceId]?.title)}</span>`);
 if(GM.nodeId)parts.push(`<span aria-current="page">${esc(GM.model.nodes[GM.nodeId]?.label)}</span>`);
 const canBack=GM.nodeId||GM.sourceId||(GM.section==='topics'&&GM.groupId!==GM.model.root);
 return `<div class="gm-location">${canBack?btn('Back','gm-back','back','small ghost'):''}<nav class="gm-breadcrumb" aria-label="Map location">${parts.join('<span aria-hidden="true">/</span>')}</nav></div>`;
}
function gmGroupCard(group,index){
 const representative=GM.model.nodes[group.representativeId],kind=group.descriptionKind;
 return `<article class="gm-card gm-group-card" style="--gm-accent:${gmAccent(group.id)}" data-group-id="${esc(group.id)}"><div class="gm-card-top"><span class="gm-card-number">${String(index+1+GM.page*8).padStart(2,'0')}</span><span>${fmt(group.nodeIds.length)} ideas${group.sourceIds.length?` · ${fmt(group.sourceIds.length)} sources`:''}</span></div><h3><button data-action="gm-open-group" data-id="${esc(group.id)}">${esc(group.title)}</button></h3>${kind==='note'&&representative?`<span class="gm-note-origin">A key idea from this group</span>`:''}<p class="gm-card-description">${esc(gmSnippet(group.description)||'Open this group to read its ideas and relationships.')}</p>${group.keyIdeas?.length?`<div class="gm-key-ideas"><span>Includes</span><p>${group.keyIdeas.slice(0,3).map(esc).join(' · ')}</p></div>`:''}<div class="gm-card-bottom"><span>${group.children.length?`${group.children.length} smaller groups`:`${group.leafIds.length} ideas to read`}</span><button class="gm-open" data-action="gm-open-group" data-id="${esc(group.id)}">Open group ${icon('chevron')}</button></div></article>`;
}
function gmNodeCard(node){
 const type=GS_TYPES[GraphMath.kind(node.kind)],sourceIds=gmSourceIds(node);
 return `<article class="gm-card gm-node-card" style="--gm-accent:${type.color}" data-node-id="${esc(node.id)}"><div class="gm-card-top"><span class="gm-kind">${esc(type.name)}</span><span>${sourceIds.length?`${sourceIds.length} linked source${sourceIds.length===1?'':'s'}`:esc(node.status||'Idea')}</span></div><h3><button data-action="gm-open-node" data-id="${esc(node.id)}">${esc(node.label)}</button></h3><p class="gm-card-description">${esc(gmSnippet(node.description)||'No notes have been saved for this idea yet. Open it to inspect connections or add a description.')}</p><div class="gm-card-bottom"><span>Read notes and connections</span><button class="gm-open" data-action="gm-open-node" data-id="${esc(node.id)}">Open idea ${icon('chevron')}</button></div></article>`;
}
function gmSourceCard(source){return `<article class="gm-card gm-source-card" data-source-id="${esc(source.id)}" style="--gm-accent:#8cb9f2"><div class="gm-card-top"><span class="gm-kind">${icon('file')}Source</span><span>${source.enabled===false?'Excluded from extraction':`${source.nodeIds.length} linked ideas`}</span></div><h3><button data-action="gm-open-source" data-id="${esc(source.id)}">${esc(source.title)}</button></h3><p class="gm-byline">${esc([source.author,source.published].filter(Boolean).join(' · ')||'Author and date not recorded')}</p><span class="gm-note-origin">${source.descriptionKind==='abstract'?'Abstract':source.descriptionKind==='excerpt'?'Source excerpt':'About this source'}</span><p class="gm-card-description">${esc(gmSnippet(source.description)||'No readable text is stored for this source yet. Open its details to inspect the available metadata.')}</p><div class="gm-card-bottom"><span>${esc(source.role||'evidence')}</span><button class="gm-open" data-action="gm-open-source" data-id="${esc(source.id)}">Read details ${icon('chevron')}</button></div></article>`;}
function gmEmpty(title,description,action=''){return `<div class="gm-empty">${icon('book')}<h3>${esc(title)}</h3><p>${esc(description)}</p>${action}</div>`;}
function gmGroupConnections(group){
 const links=GraphMap.connections(GM.model,group.id);if(!links.length)return '';
 const size=8,pages=Math.ceil(links.length/size);GM.crossPage=Math.max(0,Math.min(GM.crossPage,pages-1));
 return `<details id="gm-cross-links" class="gm-cross-links" ${GM.crossOpen?'open':''}><summary>${icon('branch')} Connections to other groups <span>${links.length}</span></summary><p>These are links already present in your graph. Open a group to continue reading.</p><div class="gm-related-groups">${links.slice(GM.crossPage*size,(GM.crossPage+1)*size).map(link=>`<div><button data-action="gm-open-group" data-id="${esc(link.groupId)}">${esc(link.title)}</button><span>${link.count} relationship${link.count===1?'':'s'}</span></div>`).join('')}</div>${pages>1?`<nav class="gm-pagination" aria-label="Related group pages">${gmButton('Previous groups','gm-cross-prev',undefined,'small ghost').replace('<button ','<button '+(!GM.crossPage?'disabled ':''))}<span>${GM.crossPage+1} of ${pages} · ${links.length} groups</span>${gmButton('Next groups','gm-cross-next',undefined,'small ghost').replace('<button ','<button '+(GM.crossPage===pages-1?'disabled ':''))}</nav>`:''}</details>`;
}
function gmGroupContent(){
 const group=GM.model.groups[GM.groupId],root=group.id===GM.model.root;
 if(!group.nodeIds.length)return gmEmpty('Your map will grow from your material.','Add sources and build a graph, or create an idea yourself.',btn('Add an idea','gs-add-node','plus','small'));
 const children=group.children.map(id=>GM.model.groups[id]),page=gmPage(children.length?children:group.leafIds.map(id=>GM.model.nodes[id]),children.length?8:GM_PAGE_SIZE);
 return `<header class="gm-content-head"><div><span class="gm-eyebrow">${root?'OVERVIEW':`LAYER ${GraphMap.path(GM.model,group.id).length}`}</span><h2>${esc(root?'Start with a topic':group.title)}</h2><p>${root?'Open one group at a time. Each layer reveals a smaller, readable part of your material.':esc(gmSnippet(group.description,420))}</p></div>${!root?btn('View these connections','gm-scope','graph','small ghost'):''}</header><div class="gm-card-grid">${children.length?page.items.map(gmGroupCard).join(''):page.items.map(gmNodeCard).join('')}</div>${gmPager(page,children.length?'groups':'ideas')}${!root?gmGroupConnections(group):''}`;
}
function gmSourcesContent(){
 const page=gmPage(GM.model.sources);
 return `<header class="gm-content-head"><div><span class="gm-eyebrow">YOUR MATERIAL</span><h2>Articles &amp; sources</h2><p>Full titles, source text and linked ideas. Read what a source is about before opening its connections.</p></div><span class="gm-total">${GM.model.sources.length} sources</span></header>${page.total?`<div class="gm-card-grid">${page.items.map(gmSourceCard).join('')}</div>${gmPager(page,'sources')}`:gmEmpty('No source files are attached.','Imported graph ideas are still available under Topics. Add a source when you want to connect them to original material.',btn('Open sources','tab','file','small','data-tab="sources"'))}`;
}
function gmSourceContent(){
 const source=GM.model.sourceById[GM.sourceId],nodes=source.nodeIds.map(id=>GM.model.nodes[id]).filter(Boolean),page=gmPage(nodes);
 return `<article id="gm-source-detail" class="gm-reading"><span class="gm-eyebrow">SOURCE</span><h2>${esc(source.title)}</h2><p class="gm-byline">${esc([source.author,source.published].filter(Boolean).join(' · ')||'Author and date not recorded')}</p><div class="gm-reading-actions">${gmButton('Read source','gm-read-source',source.id,'primary small')}${nodes.length?btn('View these connections','gm-scope','graph','small ghost'):''}</div><section class="gm-reading-notes"><h3>${source.descriptionKind==='abstract'?'Abstract':source.descriptionKind==='excerpt'?'Source excerpt':'Available text'}</h3><p class="gm-source-description">${esc(source.description||'No readable source text is stored yet.')}</p>${source.descriptionKind==='excerpt'?'<p class="gm-excerpt-note">This is an excerpt from the saved source. Read source opens the complete stored text.</p>':''}</section><h3 class="gm-section-title">Ideas linked to this source <span>${nodes.length}</span></h3>${nodes.length?`<div class="gm-card-grid">${page.items.map(gmNodeCard).join('')}</div>${gmPager(page,'ideas')}`:'<p class="gm-empty-inline">No graph ideas currently point to this source. Its text is still available above.</p>'}</article>`;
}
function gmRelations(node){
 const edges=GM.model.edges.filter(e=>e.source===node.id||e.target===node.id),pages=Math.max(1,Math.ceil(edges.length/GM_PAGE_SIZE));GM.linksPage=Math.min(GM.linksPage,pages-1);
 return `<section class="gm-node-relations"><h3 class="gm-section-title">Connections <span>${edges.length}</span></h3>${edges.length?`<div class="gm-relation-list">${edges.slice(GM.linksPage*GM_PAGE_SIZE,(GM.linksPage+1)*GM_PAGE_SIZE).map(edge=>{const target=GM.model.nodes[edge.source===node.id?edge.target:edge.source],type=gsEdgeStyle(edge.relation);return `<article class="gm-relation-row"><div><span class="gm-relation-kind" style="--gm-relation:${type.color}">${esc(edge.relation.replaceAll('_',' '))} ${edge.source===node.id?'→':'←'}</span><button class="gm-related-title" data-action="gm-open-node" data-id="${esc(target.id)}">${esc(target.label)}</button>${edge.description?`<p>${esc(gmSnippet(edge.description,300))}</p>`:''}</div>${gmButton('Inspect link','gm-open-edge',edge.id,'small ghost')}</article>`;}).join('')}</div>${pages>1?`<nav class="gm-pagination" aria-label="Connection pages">${gmButton('Previous links','gm-links-prev',undefined,'small ghost').replace('<button ','<button '+(!GM.linksPage?'disabled ':''))}<span>${GM.linksPage+1} of ${pages} · ${edges.length} relationships</span>${gmButton('Next links','gm-links-next',undefined,'small ghost').replace('<button ','<button '+(GM.linksPage===pages-1?'disabled ':''))}</nav>`:''}`:'<p class="gm-empty-inline">No connections are saved for this idea.</p>'}</section>`;
}
function gmNodeContent(){
 const node=GM.model.nodes[GM.nodeId],sourceIds=gmSourceIds(node),type=GS_TYPES[GraphMath.kind(node.kind)];
 return `<article id="gm-node-detail" class="gm-reading"><span class="gm-eyebrow" style="color:${type.color}">${esc(type.name)}</span><h2>${esc(node.label)}</h2><p class="gm-detail-description">${esc(node.description||'No notes are saved for this idea yet. Add a description in the editor.')}</p><div class="gm-reading-actions">${btn('View these connections','gm-scope','graph','small ghost')}${gmButton('Edit this idea','gm-edit-node',node.id,'small ghost')}</div>${sourceIds.length?`<section class="gm-origin"><h3 class="gm-section-title">Original sources</h3>${sourceIds.map(id=>`<button data-action="gm-open-source" data-id="${esc(id)}">${icon('file')}<span>${esc(GM.model.sourceById[id].title)}</span>${icon('chevron')}</button>`).join('')}</section>`:''}${node.evidence?.length?`<details class="gm-evidence"><summary>Source passages <span>${node.evidence.length}</span></summary>${node.evidence.map(e=>`<blockquote><p>${esc(e.quote)}</p>${GM.model.sourceById[e.source_id]?gmButton('Read source','gm-read-source',e.source_id,'small ghost'):''}</blockquote>`).join('')}</details>`:''}${gmRelations(node)}</article>`;
}
function gmSearchContent(){
 const matches=GraphMap.search(GM.model,GM.query),page=gmPage(matches);
 return `<header class="gm-content-head"><div><span class="gm-eyebrow">SEARCH</span><h2>${matches.length} result${matches.length===1?'':'s'} for “${esc(GM.query)}”</h2><p>Searching all topics, ideas and sources, including items in unopened groups.</p></div>${gmButton('Clear search','gm-clear-search',undefined,'small ghost')}</header>${matches.length?`<div class="gm-search-results">${page.items.map(item=>`<article class="gm-search-result"><span class="gm-eyebrow">${item.type==='source'?'SOURCE':item.type==='group'?'TOPIC GROUP':'IDEA'}</span><h3><button data-action="${item.type==='source'?'gm-open-source':item.type==='group'?'gm-open-group':'gm-open-node'}" data-id="${esc(item.id)}">${esc(item.title)}</button></h3><p>${esc(gmSnippet(item.description,340)||'Open this item to inspect its available details.')}</p></article>`).join('')}</div>${gmPager(page,'results')}`:gmEmpty('No matching material.','Try a shorter phrase or search for a word from a title or description.')}`;
}
function gmMapHTML(){
 const inspecting=!!(state.node||state.edge),main=GM.query.trim()?gmSearchContent():GM.nodeId?gmNodeContent():GM.sourceId?gmSourceContent():GM.section==='sources'?gmSourcesContent():gmGroupContent();
 return `${gmModeBar()}<section id="graph-map" data-map-view="${GM.section}" aria-label="Layered research map">${gmArticleBrief()}<div class="gm-toolbar"><div class="gm-tabs" role="group" aria-label="Map contents"><button data-action="gm-topics" aria-pressed="${GM.section==='topics'}">${icon('branch')}Topics</button><button data-action="gm-sources" aria-pressed="${GM.section==='sources'}">${icon('file')}Articles &amp; sources</button></div><label class="gm-search">${icon('search')}<input id="gm-search" type="search" aria-label="Search topics, ideas and sources" placeholder="Find a topic, source or idea…" value="${esc(GM.query)}"></label></div>${gmBreadcrumb()}<div class="gm-workspace ${inspecting?'gm-has-inspector':''}"><section id="gm-main" class="gm-main">${main}</section>${inspecting?directionHTML():''}</div><footer class="gm-footer"><span>${fmt(GM.model.counts.nodes)} ideas · ${fmt(GM.model.counts.edges)} relationships · ${fmt(GM.model.counts.sources)} sources</span><div>${btn('Add idea','gs-add-node','plus','small ghost')}${btn('Connect ideas','gs-add-edge','branch','small ghost',state.p.graph.nodes.length<2?'disabled':'')}${btn('Find a path','find-path','branch','small ghost')}<details class="gm-tools"><summary>Graph tools</summary><div>${btn('Undo graph edit','gs-undo','refresh','small ghost',!GS.canUndo||busy()?'disabled':'')}${btn('Import graph','import-graph','upload','small ghost')}${btn('Rebuild graph','run-graph','refresh','small ghost',busy()?'disabled':'')}</div></details></div></footer></section>`;
}
const gmPreviousGraphHTML=graphHTML;
graphHTML=function(){gsEnsure();gmEnsure();return GM.view==='connections'?gmModeBar()+gmPreviousGraphHTML():gmMapHTML();};

function gmShowConnections(scoped){
 gsGuard(()=>{
  GM.view='connections';GS.scopeIds=null;state.search='';state.path=[];GS.view.kind='';GS.view.relation='';GS.view.hops=0;GS.view.fit=true;GS.centerOn=null;
  if(scoped&&GM.nodeId){state.node=GM.nodeId;state.edge=null;GS.view.hops=1;GS.centerOn=GM.nodeId;}
  else{state.node=null;state.edge=null;if(scoped){const ids=GM.sourceId?GM.model.sourceById[GM.sourceId].nodeIds:GM.model.groups[GM.groupId].nodeIds;GS.scopeIds=[...ids];}}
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
 if(state.p&&GS.dirty&&['find-path','angle-graph','gm-read-source','source','evidence','import-graph'].includes(action)){gsGuard(()=>handleAction(el).catch(error=>toast(error.message,true)));return;}
 if(state.p&&action==='get-path'){
  const a=$('#path-a')?.value,b=$('#path-b')?.value;if(!a||!b)return;
  const run=async()=>{gmEnsure();const pid=state.p.id,request=++GM.pathRequest,result=await api('/projects/'+pid+'/graph/path?a='+encodeURIComponent(a)+'&b='+encodeURIComponent(b));if(state.p?.id!==pid||GM.pathRequest!==request||state.tab!=='graph')return;closeModal();if(!result.path.length){toast('No connection was found.');return;}gmPathConnections(result.path);};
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
   else if(action==='gs-create-node'&&state.node){gmEnsure();GM.nodeId=state.node;GM.sourceId='';GM.groupId=GM.model.nodeGroups[state.node]||GM.model.root;gmRefresh();}
  }
  return result;
 }
 gmEnsure();
 if(action==='gm-home'||action==='gm-topics'){gmOpenGroup(GM.model.root);return;}
 if(action==='gm-open-group'){gmOpenGroup(el.dataset.id);return;}
 if(action==='gm-open-node'){gmOpenNode(el.dataset.id);return;}
 if(action==='gm-open-source'){gmOpenSource(el.dataset.id);return;}
 if(action==='gm-open-edge'){gmOpenEdge(el.dataset.id);return;}
 if(action==='gm-sources'){gmNavigate(()=>{GM.section='sources';GM.sourceId='';GM.nodeId='';GM.view='map';});return;}
 if(action==='gm-back'){
  if(GM.nodeId){if(GM.sourceId)gmOpenSource(GM.sourceId);else gmOpenGroup(GM.groupId);return;}
  if(GM.sourceId){gmNavigate(()=>{GM.sourceId='';GM.nodeId='';GM.section='sources';});return;}
  gmOpenGroup(GM.model.groups[GM.groupId]?.parent||GM.model.root);return;
 }
 if(action==='gm-map'){
  gsGuard(()=>{GS.dirty=false;GM.view='map';if(state.node&&GM.model.nodes[state.node]){GM.nodeId=state.node;GM.groupId=GM.model.nodeGroups[state.node]||GM.model.root;if(!GM.sourceId)GM.section='topics';}else if(!GM.nodeId)state.edge=null;document.body.classList.remove('graph-expanded');gmRefresh();});return;
 }
 if(action==='gm-connections'||action==='gm-all-connections'){gmShowConnections(false);return;}
 if(action==='gm-scope'){gmShowConnections(true);return;}
 if(action==='gm-read-source'){await sourceDialog(el.dataset.id);return;}
 if(action==='gm-edit-node'){gsGuard(()=>{GS.dirty=false;state.node=el.dataset.id;state.edge=null;gmRefresh();$('#gs-label')?.focus();$('.gs-inspector')?.scrollIntoView({block:'nearest'});});return;}
 if(action==='gm-clear-search'){GM.query='';GM.page=0;gmRefresh();$('#gm-search')?.focus();return;}
 if(action==='gm-next'||action==='gm-prev'){GM.page=Math.max(0,GM.page+(action==='gm-next'?1:-1));gmRefresh();$('#gm-main')?.scrollIntoView({block:'start'});return;}
 if(action==='gm-links-next'||action==='gm-links-prev'){GM.linksPage=Math.max(0,GM.linksPage+(action==='gm-links-next'?1:-1));gmRefresh();$('.gm-node-relations')?.scrollIntoView({block:'start'});}
 if(action==='gm-cross-next'||action==='gm-cross-prev'){GM.crossPage=Math.max(0,GM.crossPage+(action==='gm-cross-next'?1:-1));GM.crossOpen=true;gmRefresh();$('.gm-cross-links')?.scrollIntoView({block:'start'});}
};
document.addEventListener('input',event=>{
 if(event.target.id!=='gm-search')return;
 GM.query=event.target.value;GM.page=0;clearTimeout(GM.queryTimer);
 GM.queryTimer=setTimeout(()=>{if(state.p?.id===GM.pid&&state.tab==='graph'&&GM.view==='map')gmRefresh(true);},160);
});
document.addEventListener('graphpaper-project-saved',()=>{if(state.p&&state.tab==='graph'&&GM.view==='map')gmRefresh(true);});
document.addEventListener('toggle',event=>{if(event.target.id==='gm-cross-links'&&event.target.isConnected)GM.crossOpen=event.target.open;},true);
const gmPreviousRender=render;
render=function(){gmPreviousRender();const map=!!state.p&&state.tab==='graph'&&GM.view==='map';document.body.classList.toggle('map-workspace',map);if(map){const actions=$('.workspace-head .header-actions'),bar=$('.gm-modebar');if(actions&&bar)bar.append(actions);}};
if(state.p||state.projects.length)render();
