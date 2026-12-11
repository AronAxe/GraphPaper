'use strict';

function glOpen(groupId, noteId = '') {
 const model = GM.model;
 const group = model.groups[groupId] || model.groups[model.root];
 gmNavigate(() => {
  GM.view = 'map';
  GM.section = 'layers';
  GM.groupId = group.id;
  GM.nodeId = model.nodes[noteId] ? noteId : '';
  GM.sourceId = '';
 }, () => $('#gl-center')?.focus({preventScroll:true}));
}

function glLayer() {
 const m = GM.model, group = m.groups[GM.groupId] || m.groups[m.root], node = m.nodes[GM.nodeId];
 const members = new Map(), neighbors = new Map();
 let tiles;
 if (node) {
  for (const edge of m.incident[node.id]) {
   const other = edge.source === node.id ? edge.target : edge.source;
   if (other === node.id) continue;
   if (!neighbors.has(other)) neighbors.set(other, []);
   neighbors.get(other).push(edge);
  }
  tiles = [...neighbors.keys()].sort((a,b) => m.nodes[a].label.localeCompare(m.nodes[b].label))
   .map(id => ({id,kind:'node',title:m.nodes[id].label,caption:neighbors.get(id)[0].relation.replaceAll('_',' ')}));
 } else if (group.children.length) {
  tiles = group.children.map(id => {
   const child = m.groups[id];
   for (const nid of child.nodeIds) members.set(nid,id);
   return {id,kind:'group',title:child.title,caption:`${fmt(child.nodeIds.length)} notes`};
  });
 } else {
  tiles = group.leafIds.map(id => {
   members.set(id,id);
   return {id,kind:'node',title:m.nodes[id].label,caption:m.nodes[id].reading_role || m.nodes[id].kind};
  });
 }
 const page = gmPage(tiles,window.innerWidth < 750 ? 2 : 4);
 const pairs = new Map(), visible = new Set(page.items.map(row => row.id));
 if (!node) {
  for (const edge of m.edges) {
   const left=members.get(edge.source), right=members.get(edge.target);
   if (left===right || !visible.has(left) || !visible.has(right)) continue;
   const endpoints = [left,right].sort(), key = JSON.stringify(endpoints);
   if (!pairs.has(key)) pairs.set(key,{ends:endpoints,edges:[]});
   pairs.get(key).edges.push(edge);
  }
 }
 return {node,group,tiles:page.items,page,pairs:[...pairs.values()],neighbors};
}

function glRelation(edge) {
 const m = GM.model;
 return `<li><strong>${esc(m.nodes[edge.source].label)}</strong> <em>${esc(edge.relation.replaceAll('_',' '))}</em> <strong>${esc(m.nodes[edge.target].label)}</strong>
 ${edge.description?`<p>${esc(edge.description)}</p>`:''}${(edge.evidence||[]).filter(ev=>ev.verified).map(ev=>`<blockquote>${esc(ev.quote)}</blockquote>`).join('')}</li>`;
}

function glHTML() {
 const m = GM.model;
 if (!m.counts.nodes) return gmEmpty('Build a graph from your sources','Add the articles or notes you want to work with, then build their graph.',btn('Open sources','tab','file','small','data-tab="sources"')+btn('Build graph','run-graph','graph','small primary'));
 const {group,node,tiles,page,pairs,neighbors} = glLayer();
 const scope = node || group;
 const root = group.id===m.root, title = node?.label || (root?state.p.title:group.title);
 const links = node ? tiles.map(t=>({title:t.title,edges:neighbors.get(t.id)})) :
  pairs.map(pair=>({title:pair.ends.map(id=>tiles.find(t=>t.id===id).title).join(' ↔ '),edges:pair.edges}));
 const location = GraphMap.path(m,group.id);
 const crumbs = location.map(g=>gmButton(g.parent?g.title:'Whole graph','gl-group',g.id,'small ghost')).join('<span aria-hidden="true">›</span>');
 const back = node ? group.id : group.parent;
 return `<section class="gl-explorer" aria-label="Layered knowledge graph">
 <div class="gl-head"><div><h2>${node?'Connected notes':root?'Research graph':'Inside this group'}</h2><p>${node?'Each line below is a saved relationship. Open a connected note to follow it.':'Open a group to see the next layer. Open a note to read its source and follow its links.'}</p></div>
 ${back?gmButton(node?'Back to group':'Up one layer','gl-group',back,'small'):''}</div>
 ${(!root||node)?`<nav class="gl-breadcrumb" aria-label="Graph location">${crumbs}${node?'<span>› Note</span>':''}</nav>`:''}
 <div class="gl-board" id="gl-board"><svg id="gl-lines" aria-label="Connections between the visible items" role="img"></svg>
 <div class="gl-parent" id="gl-center" tabindex="-1"><small>${node?'Selected note':root?'Project':'Topic group'}</small><strong>${esc(title)}</strong>
 ${!root&&!node?gwUse('group',group.id):''}</div>
 <div class="gl-row" style="--tiles:${Math.max(1,tiles.length)}">${tiles.map((t,i)=>`<button data-action="${t.kind==='group'?'gl-group':'gl-node'}" data-id="${esc(t.id)}" data-slot="${i}" class="gl-tile" style="--tile-accent:${gmAccent(t.id)}">
 <span>${esc(t.kind==='group'?'Topic group':t.caption)}</span><strong>${esc(t.title)}</strong><small>${esc(t.kind==='group'?`Open ${t.caption}`:'Read note')} ${icon('chevron')}</small></button>`).join('')}</div>
 ${tiles.length?'':`<p class="gl-none">${node?'This note has no saved connections.':''}</p>`}</div>
 <div class="gl-foot"><span><i class="gl-key ${node?'real':''}"></i>${node?'Saved link':'Group membership'} ${!node&&pairs.length?'<i class="gl-key real"></i>Saved links between branches':''}</span>${gmPager(page,node?'neighbors':group.children.length?'groups':'notes')}</div>
 ${links.length?`<details class="gl-relations"><summary>Read the links shown here (${links.reduce((n,r)=>n+r.edges.length,0)})</summary>${links.map(row=>`<details><summary>${esc(row.title)} · ${row.edges.length}</summary><ul>${row.edges.map(glRelation).join('')}</ul></details>`).join('')}</details>`:''}
 ${node?gmNodeContent():''}</section>`;
}

function glDraw() {
 const board=$('#gl-board'), svg=$('#gl-lines'), center=$('#gl-center');
 if (!board || !svg || !center) return;
 const {node,tiles,pairs}=glLayer();
 const rect=board.getBoundingClientRect();
 const point=(el,top)=>{const r=el.getBoundingClientRect();return {x:r.left+r.width/2-rect.left,y:(top?r.top:r.bottom)-rect.top};};
 const origin=point(center,false), items=[...board.querySelectorAll('[data-slot]')];
 if (items.length!==tiles.length) return;
 svg.setAttribute('viewBox',`0 0 ${rect.width} ${rect.height}`);
 const parts=[];
 items.forEach(el=>{
  const end=point(el,true), middle=(origin.y+end.y)/2;
  parts.push(`<path class="${node?'gl-real':'gl-membership'}" d="M${origin.x} ${origin.y} C${origin.x} ${middle} ${end.x} ${middle} ${end.x} ${end.y}"/>`);
 });
 const index=new Map(tiles.map((t,i)=>[t.id,i]));
 const floor=Math.max(0,...items.map(el=>point(el,false).y));
 pairs.forEach((pair,i)=>{
  const left=point(items[index.get(pair.ends[0])],false),right=point(items[index.get(pair.ends[1])],false);
  const y=floor+11+i*5;
  parts.push(`<path class="gl-real" d="M${left.x} ${left.y} V${y-4} Q${left.x} ${y} ${left.x+Math.sign(right.x-left.x)*5} ${y} H${right.x-Math.sign(right.x-left.x)*5} Q${right.x} ${y} ${right.x} ${y-4} V${right.y}"/>`);
 });
 svg.innerHTML=parts.join('');
}
let glObserver;
function glObserve() {
 glObserver?.disconnect();
 const board=$('#gl-board');
 if (!board) return;
 glObserver=new ResizeObserver(glDraw);
 glObserver.observe(board);
 glDraw();
}
function glAfterRender(){
 glObserve();
 const job=state.job;
 if(state.p?.id===job?.project_id&&job?.action==='note-wording'&&job.state==='completed'&&GW.reviewJob!==job.id){
  GW.reviewJob=job.id;
  if(state.tab==='graph'&&!document.querySelector('.modal')){
   if(state.p.note_suggestions?.length)gwWords('');
   else toast('The model returned no wording supported by an exact source passage.');
  }
 }
};
const glBreakpoint=window.matchMedia('(max-width: 749px)');
glBreakpoint.addEventListener('change',()=>{if($('#gl-board'))gmRefresh();});

