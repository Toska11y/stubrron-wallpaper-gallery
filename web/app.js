'use strict';

const $ = (s, root = document) => root.querySelector(s);
const $$ = (s, root = document) => [...root.querySelectorAll(s)];
const esc = value => String(value ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const paths = {
  snow:'<path d="M12 2v20M3.34 7l17.32 10M3.34 17 20.66 7M9 4l3 3 3-3M9 20l3-3 3 3M3.6 10.6 7.7 9.5 6.6 5.4M17.4 18.6l-1.1-4.1 4.1-1.1M6.6 18.6l1.1-4.1-4.1-1.1M20.4 10.6l-4.1-1.1 1.1-4.1"/>',
  orbit:'<circle cx="12" cy="12" r="7"/><path d="M4 5c3-3 9-2 14 2s5 9 2 12M7 20c-3-2-4-7-1-12s8-7 13-5"/><circle cx="17.5" cy="7" r="1.3" fill="currentColor" stroke="none"/>',
  grid:'<rect x="3" y="3" width="7" height="7" rx="1.5"/><rect x="14" y="3" width="7" height="7" rx="1.5"/><rect x="3" y="14" width="7" height="7" rx="1.5"/><rect x="14" y="14" width="7" height="7" rx="1.5"/>',
  heart:'<path d="M20.8 4.6a5.5 5.5 0 0 0-7.8 0L12 5.7l-1.1-1.1a5.5 5.5 0 0 0-7.8 7.8L12 21l8.8-8.6a5.5 5.5 0 0 0 0-7.8Z"/>',
  clock:'<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
  inbox:'<path d="m4 4-2 11v5h20v-5L20 4H4Z"/><path d="M2 15h6l1 3h6l1-3h6"/>',
  history:'<path d="M3 11a9 9 0 1 1 2.6 7.4M3 4v7h7M12 7v5l4 2"/>',
  folder:'<path d="M3 6a2 2 0 0 1 2-2h5l2 3h7a2 2 0 0 1 2 2v10a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2Z"/>',
  'folder-plus':'<path d="M3 6a2 2 0 0 1 2-2h5l2 3h7a2 2 0 0 1 2 2v10a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2Z"/><path d="M12 11v6M9 14h6"/>',
  album:'<rect x="4" y="3" width="16" height="18" rx="2"/><path d="M8 3v18M12 8h4M12 12h4"/>',
  plus:'<path d="M12 5v14M5 12h14"/>', close:'<path d="m6 6 12 12M18 6 6 18"/>',
  chevron:'<path d="m9 5 7 7-7 7"/>',left:'<path d="m15 5-7 7 7 7"/>',
  search:'<circle cx="10.5" cy="10.5" r="6.5"/><path d="m16 16 5 5"/>',
  sliders:'<path d="M4 7h9m4 0h3M4 17h3m4 0h9"/><circle cx="15" cy="7" r="2"/><circle cx="9" cy="17" r="2"/>',
  refresh:'<path d="M20 7a9 9 0 0 0-15-2L2 8m0-5v5h5M4 17a9 9 0 0 0 15 2l3-3m0 5v-5h-5"/>',
  shuffle:'<path d="M3 5h3c5 0 7 14 12 14h3M3 19h3c2.2 0 3.8-2.5 5.5-5.5M13 9.5C14.5 7 16 5 18 5h3m-4-4 4 4-4 4m0 6 4 4-4 4"/>',
  'check-square':'<rect x="3" y="3" width="18" height="18" rx="3"/><path d="m7 12 3 3 7-7"/>',
  check:'<path d="m5 12 4 4L19 6"/>', monitor:'<rect x="2" y="3" width="20" height="14" rx="2"/><path d="M8 21h8M12 17v4"/>',
  layers:'<path d="m12 3 10 5-10 5L2 8l10-5Zm-10 9 10 5 10-5M2 16l10 5 10-5"/>',
  compare:'<path d="M12 2v20M9 4H4a2 2 0 0 0-2 2v12a2 2 0 0 0 2 2h5M15 4h5a2 2 0 0 1 2 2v12a2 2 0 0 1-2 2h-5"/><path d="m5 12 3-3v6l-3-3Zm14 0-3-3v6l3-3Z"/>',
  edit:'<path d="m16 3 5 5-12 12-6 1 1-6L16 3ZM13 6l5 5"/>',
  tag:'<path d="M3 3h8l11 11-8 8L3 11V3Z"/><circle cx="7.5" cy="7.5" r="1"/>',
  copy:'<rect x="8" y="8" width="13" height="13" rx="2"/><path d="M16 8V3H3v13h5"/>',
  trash:'<path d="M3 6h18M9 6V3h6v3M5 6l1 15h12l1-15M10 10v7M14 10v7"/>',
  expand:'<path d="M8 3H3v5M16 3h5v5M3 16v5h5M21 16v5h-5"/>',
  minus:'<path d="M5 12h14"/>', sun:'<circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M2 12h2M20 12h2M5 5l1.5 1.5M17.5 17.5 19 19M5 19l1.5-1.5M17.5 6.5 19 5"/>',
  image:'<rect x="3" y="3" width="18" height="18" rx="2"/><circle cx="8" cy="8" r="1.5"/><path d="m21 15-6-6L3 21"/>',
  external:'<path d="M14 3h7v7M21 3l-11 11M10 3H3v18h18v-7"/>',
  info:'<circle cx="12" cy="12" r="9"/><path d="M12 11v6M12 7h.01"/>',
};
const icon = name => `<svg viewBox="0 0 24 24" aria-hidden="true">${paths[name] || paths.image}</svg>`;
$$('[data-icon]').forEach(el => el.innerHTML = icon(el.dataset.icon));

let state = {items:[],albums:[],folders:[],history:[],stats:{total:0,favorites:0,pending:0},scan:{},screen:{width:1920,height:1080},current_id:null};
let loaded = false, stateSignature = '', fetching = false, view = 'all', selectedId = null, batchMode = false;
let selected = new Set(), visibleItems = [], toastTimer = null, lastFocused = null, viewerMode = 'image', viewerId = null, viewerIds = [], viewerIndex = 0;
let zoom = 1, panX = 0, panY = 0, fitZoom = 1, desktopMode = 'fill', compareIds = [];
const modes = {fill:'填充',fit:'适应',stretch:'拉伸',center:'居中',tile:'平铺'};
const byId = id => state.items.find(i => i.id === id);
const available = item => item && !item.missing;
const media = (item, thumb=false) => `/media/${encodeURIComponent(item.id)}?v=${encodeURIComponent(item.modified_at || '')}${thumb?'&thumb=1':''}`;
const sizeText = n => n >= 1048576 ? `${(n/1048576).toFixed(1)} MB` : `${Math.round((n||0)/1024)} KB`;
const dateText = date => {const d=new Date(date);return Number.isNaN(d.getTime())?'—':d.toLocaleString('zh-CN',{month:'2-digit',day:'2-digit',hour:'2-digit',minute:'2-digit'});};
const parseTags = value => [...new Set(value.split(/[,，\n]/).map(v=>v.trim()).filter(Boolean))];

async function api(path, body) {
  const options = body === undefined ? {} : {method:'POST',headers:{'Content-Type':'application/json','X-App-Token':$('meta[name="api-token"]').content},body:JSON.stringify(body)};
  const response = await fetch(path, {...options,cache:'no-store'});
  let data;
  try {data = await response.json();} catch (_) {throw new Error('本地服务暂时没有正确响应，请重试。');}
  if (!response.ok) throw new Error(data.error || '操作没有完成，请重试。');
  return data;
}
function toast(message, error=false) {clearTimeout(toastTimer);$('#toast').textContent=message;$('#toast').className=`toast show${error?' error':''}`;toastTimer=setTimeout(()=>$('#toast').classList.remove('show'),error?6000:3200);}
async function refresh(force=false) {
  if(fetching)return;
  fetching=true;
  try {
    const data=await api('/api/state');
    const signature=JSON.stringify({items:data.items,albums:data.albums,folders:data.folders,history:data.history,current:data.current_id});
    if(!loaded){desktopMode=data.display_mode||'fill';$('#desktop-mode-default').value=desktopMode;}
    state=data;loaded=true;$('#connection-error').classList.add('hidden');
    if(force || signature!==stateSignature){stateSignature=signature;const valid=new Set(state.items.map(i=>i.id));selected=new Set([...selected].filter(id=>valid.has(id)));renderSidebar();renderGallery();renderBatch();if(selectedId&&!byId(selectedId))closeDetail();}
    renderStatus();
  } catch(error){$('#connection-error').innerHTML=`${icon('info')}<span>${esc(error.message)}</span><button data-action="retry">重新连接</button>`;$('#connection-error').classList.remove('hidden');$('#scan-status').textContent='连接暂时中断，已显示的内容会保留';$('#scan-dot').className='status-dot warning';if(!loaded)$('#gallery').innerHTML=empty('暂时没有连接上','本地图库服务可能还在启动，稍后重试即可。','retry','重新连接');}
  finally{fetching=false;}
}
async function mutate(path, body, message, detail=true) {const result=await api(path,body);await refresh(true);if(detail&&selectedId&&!$('#detail').classList.contains('hidden'))renderDetail();if(message)toast(message);return result;}
function renderStatus(){const scan=state.scan||{};$('#scan-dot').className=`status-dot${scan.error?' warning':scan.running?' busy':''}`;$('#scan-status').textContent=scan.error?`扫描提示：${scan.error}`:scan.running?'正在整理新壁纸…':`文件夹自动同步${scan.last_scan?' · '+dateText(scan.last_scan):''}`;}
function renderSidebar(){
  $('#quick-nav').innerHTML=[['all','全部壁纸',state.stats.total],['favorites','我的收藏',state.stats.favorites],['pending','待挑选',state.stats.pending]].map(([id,label,count])=>`<button class="quick-tab ${view===id?'active':''}" aria-pressed="${view===id}" data-action="navigate" data-view="${id}">${esc(label)}<b>${count}</b></button>`).join('');
  const old=$('#folder-filter').value;
  $('#folder-filter').innerHTML='<option value="all">全部文件夹</option>'+state.folders.map(f=>`<option value="${esc(f.id)}">${esc(f.path.split(/[\\/]/).filter(Boolean).pop()||f.path)}</option>`).join('');
  if([...$('#folder-filter').options].some(o=>o.value===old))$('#folder-filter').value=old;
}
function filterItems(){
  let items=[...state.items];
  if(view==='favorites')items=items.filter(i=>i.favorite);
  if(view==='pending')items=items.filter(i=>!i.reviewed);
  const q=$('#search').value.trim().toLocaleLowerCase();
  if(q)items=items.filter(i=>[i.title,i.filename,i.notes,...(i.tags||[])].join(' ').toLocaleLowerCase().includes(q));
  const orientation=$('#orientation').value,res=$('#resolution').value,ratio=$('#ratio').value,folderId=$('#folder-filter').value;
  if(orientation!=='all')items=items.filter(i=>orientation==='landscape'?i.width>i.height:orientation==='portrait'?i.width<i.height:i.width===i.height);
  const mins={'4k':[3840,2160],'2k':[2560,1440],'1080':[1920,1080]};
  if(mins[res])items=items.filter(i=>Math.max(i.width,i.height)>=mins[res][0]&&Math.min(i.width,i.height)>=mins[res][1]);
  if(ratio!=='all'){const target=ratio==='screen'?state.screen.width/state.screen.height:ratio.split(':').reduce((a,b)=>a/b);items=items.filter(i=>Math.abs(i.width/i.height-target)/target<.025);}
  if(folderId!=='all'){const folder=state.folders.find(f=>f.id===folderId);if(folder){const path=folder.path.replace(/\\/g,'/').toLowerCase().replace(/\/$/,'')+'/';items=items.filter(i=>i.path.replace(/\\/g,'/').toLowerCase().startsWith(path));}}
  const sort=$('#sort').value;items.sort((a,b)=>sort==='name'?a.title.localeCompare(b.title,'zh-CN'):sort==='pixels'?b.width*b.height-a.width*a.height:sort==='size'?b.size-a.size:new Date(sort==='modified'?b.modified_at:b.added_at)-new Date(sort==='modified'?a.modified_at:a.added_at));
  const total=items.length;
  if($('#collapse-groups').checked){const seen=new Set();items=items.filter(i=>{if(!i.group_id)return true;if(seen.has(i.group_id))return false;seen.add(i.group_id);return true;});}
  return {items,total};
}
function activeFilters(){return ['orientation','resolution','ratio','folder-filter'].filter(id=>$('#'+id).value!=='all').length;}
function empty(title,description,action='folders',label='添加壁纸文件夹',extra=''){return `<div class="empty-state"><div class="empty-orbit" aria-hidden="true">${icon('image')}</div><h2>${esc(title)}</h2><p>${esc(description)}</p>${extra}<div class="empty-actions"><button class="button primary" data-action="${action}">${icon(action==='folders'?'folder-plus':'refresh')}${esc(label)}</button></div></div>`;}
function renderGallery(){
  const titles={all:['全部壁纸','让喜欢的画面，陪你度过每一天。','图库'],favorites:['我的收藏','每一张，都是想多看一眼的心动。','心动收藏'],pending:['待挑选','慢慢挑选，把喜欢的留下来。','等待你的目光']};
  const [title,desc,label]=titles[view]||titles.all;
  $('#collection-label').textContent=label;
  const count=activeFilters();$('#filter-count').textContent=count;$('#filter-count').classList.toggle('hidden',!count);$('#clear-filter').classList.toggle('hidden',!count&&!$('#search').value);
  const filtered=filterItems();visibleItems=filtered.items;
  $('#result-count').textContent=`${filtered.total} 张${filtered.items.length!==filtered.total?' · '+filtered.items.length+' 组画面':''}`;
  $('#batch-toggle').innerHTML=`${icon(batchMode?'close':'check-square')}${batchMode?'退出多选':'多选'}`;
  $('#gallery').classList.toggle('batch-mode',batchMode);
  if(!state.items.length){const defaultPath=state.folders[0]?.path;$('#gallery').innerHTML=empty('第一份心动，从这里开始','把处理好的壁纸放进下方文件夹，或添加你已有的壁纸目录。新画面会自动出现在这里。','folders','管理壁纸文件夹',defaultPath?`<div class="empty-path">${esc(defaultPath)}</div>`:'');return;}
  if(!visibleItems.length){$('#gallery').innerHTML=empty(view==='pending'?'新壁纸已经挑选完啦':'这里还没有符合条件的画面',view==='favorites'?'点击壁纸上的爱心，把喜欢的画面收进这里。':'试试其他关键词，或放宽一下筛选条件。',view==='favorites'||view==='pending'?'home':'reset-filters',view==='favorites'||view==='pending'?'看看全部壁纸':'清除筛选');return;}
  $('#gallery').innerHTML=visibleItems.map(item=>{
    const group=item.group_id?state.items.filter(i=>i.group_id===item.group_id):[];
    return `<article class="wallpaper-card ${selectedId===item.id||selected.has(item.id)?'selected':''} ${item.missing?'missing':''}" tabindex="0" data-card="${esc(item.id)}" aria-label="${esc(item.title)}，${item.width} × ${item.height}${item.missing?'，文件已离线':''}" aria-selected="${selected.has(item.id)}"><div class="card-image"><img src="${media(item,true)}" alt="${esc(item.title)}" loading="lazy" decoding="async"><button class="card-select ${selected.has(item.id)?'checked':''}" data-action="select" data-id="${esc(item.id)}" title="${selected.has(item.id)?'取消选择':'选择此壁纸'}" aria-label="${selected.has(item.id)?'取消选择':'选择此壁纸'}" aria-pressed="${selected.has(item.id)}">${icon('check')}</button><button class="card-like ${item.favorite?'active':''}" data-action="favorite" data-id="${esc(item.id)}" title="${item.favorite?'取消收藏':'加入收藏'}" aria-label="${item.favorite?'取消收藏':'加入收藏'}" aria-pressed="${item.favorite}">${icon('heart')}</button>${state.current_id===item.id?'<span class="image-badge current-tag">上次应用</span>':item.missing?'<span class="image-badge">文件暂不可用</span>':item.version_label?`<span class="image-badge">${esc(item.version_label)}</span>`:''}${group.length>1?`<span class="image-badge version-badge">${icon('layers')}${group.length} 个版本</span>`:''}</div><div class="card-info"><div class="card-title"><span title="${esc(item.title)}">${esc(item.title)}</span>${!item.reviewed?'<i class="new-dot" title="还未挑选"></i>':''}</div><div class="card-subline"><div class="card-tags">${(item.tags||[]).slice(0,2).map(t=>`<span class="card-tag">${esc(t)}</span>`).join('')}</div><span>${item.width} × ${item.height}</span></div></div></article>`;
  }).join('');
}
function navigate(next){view=next;selected.clear();batchMode=false;closeDetail();renderSidebar();renderGallery();renderBatch();$('#gallery-scroll').scrollTop=0;}
function resetFilters(){for(const id of ['orientation','resolution','ratio','folder-filter'])$('#'+id).value='all';$('#search').value='';renderGallery();}
function selectItem(id){batchMode=true;selected.has(id)?selected.delete(id):selected.add(id);renderGallery();renderBatch();}
function renderBatch(){const bar=$('#batch-bar');bar.classList.toggle('hidden',!batchMode);if(!batchMode)return;bar.innerHTML=`<strong>已选 ${selected.size} 张</strong><button class="text-button" data-action="select-all">全选</button><span class="bar-divider"></span><button class="button soft" data-action="batch-favorite" ${!selected.size?'disabled':''}>${icon('heart')}收藏</button><button class="button soft" data-action="batch-tags" ${!selected.size?'disabled':''}>标签</button><button class="button soft" data-action="batch-reviewed" ${!selected.size?'disabled':''}>已看</button><button class="button soft" data-action="group" ${selected.size<2?'disabled':''}>合为版本</button><button class="button soft" data-action="batch-compare" ${selected.size!==2?'disabled':''}>对比</button><button class="icon-button" data-action="batch-trash" title="移入回收站" aria-label="移入回收站" ${!selected.size?'disabled':''}>${icon('trash')}</button><button class="icon-button" data-action="batch" title="退出多选" aria-label="退出多选">${icon('close')}</button>`;}
function showDetail(id){if(!byId(id))return;selectedId=id;$('#detail').classList.remove('hidden');renderDetail();$$('.wallpaper-card').forEach(c=>c.classList.toggle('selected',c.dataset.card===id||selected.has(c.dataset.card)));}
function closeDetail(){selectedId=null;$('#detail').classList.add('hidden');$$('.wallpaper-card').forEach(c=>c.classList.toggle('selected',selected.has(c.dataset.card)));}
function renderDetail(){
  const item=byId(selectedId);if(!item)return closeDetail();const group=item.group_id?state.items.filter(i=>i.group_id===item.group_id):[];
  $('#detail').innerHTML=`<header class="detail-header"><span>壁纸详情</span><button class="icon-button" data-action="close-detail" aria-label="关闭详情">${icon('close')}</button></header><img class="detail-preview" src="${media(item,true)}" alt="${esc(item.title)}" data-action="preview" data-id="${esc(item.id)}"><div class="detail-title"><h2>${esc(item.title)}</h2><button class="icon-button" data-action="edit" data-id="${esc(item.id)}" title="编辑信息" aria-label="编辑信息">${icon('edit')}</button></div><div class="detail-meta"><div><span>实际尺寸</span><strong>${item.width} × ${item.height}</strong></div><div><span>文件大小</span><strong>${sizeText(item.size)} · ${esc(item.format)}</strong></div><div><span>入库时间</span><strong>${dateText(item.added_at)}</strong></div><div><span>处理记录</span><strong>${esc(item.version_label||'未标记')}</strong></div></div>${item.missing?'<p class="danger-note">文件暂时不可用。请检查原文件和目录连接。</p>':''}<div class="detail-actions"><button class="button primary" data-action="apply-dialog" data-id="${esc(item.id)}" ${item.missing?'disabled':''}>${icon('monitor')}一键设为桌面</button><button class="button soft" data-action="simulate" data-id="${esc(item.id)}" ${item.missing?'disabled':''}>桌面模拟</button></div><div class="detail-actions"><button class="button ${item.favorite?'pink':'soft'}" data-action="favorite" data-id="${esc(item.id)}">${icon('heart')}${item.favorite?'已收藏':'加入收藏'}</button><button class="button soft" data-action="reviewed" data-id="${esc(item.id)}">${icon('check')}${item.reviewed?'已看 · 撤回':'标记已看'}</button></div><section class="detail-section"><header><h3>标签</h3><button class="text-button" data-action="edit" data-id="${esc(item.id)}">编辑</button></header><div class="detail-chips">${(item.tags||[]).map(t=>`<span>${esc(t)}</span>`).join('')}${!item.tags?.length?'<span class="quiet">还没有标签，点击编辑补充。</span>':''}</div></section><section class="detail-section ${group.length?'':'hidden'}"><header><h3>作品版本${group.length?' · '+group.length:''}</h3>${group.length>=2?`<button class="text-button" data-action="compare-group" data-id="${esc(item.id)}">${icon('compare')}对比</button>`:''}</header>${group.length?`<div class="version-list">${group.map(v=>`<button class="version-row ${v.id===item.id?'active':''}" data-action="detail" data-id="${esc(v.id)}"><img src="${media(v,true)}" alt=""><div><strong>${esc(v.version_label||v.title)}</strong><small>${v.width} × ${v.height}${v.missing?' · 离线':''}</small></div></button>`).join('')}</div><button class="text-button" data-action="ungroup" data-id="${esc(item.id)}" style="margin-top:7px">将此图移出版本组</button>`:'<p>多选原图与成品，点击「合为版本」，就能放在一起比较。</p>'}</section>${item.notes?`<section class="detail-section"><header><h3>小记</h3></header><p class="detail-note">${esc(item.notes)}</p></section>`:''}${item.source?`<section class="detail-section"><header><h3>来源</h3></header><p class="detail-note">${esc(item.source)}</p></section>`:''}<div class="detail-files"><button class="button soft" data-action="reveal" data-id="${esc(item.id)}">${icon('folder')}所在目录</button><button class="button soft" data-action="copy" data-id="${esc(item.id)}">${icon('copy')}复制路径</button><button class="button danger" data-action="trash" data-id="${esc(item.id)}" ${item.missing?'disabled':''}>${icon('trash')}回收站</button></div><p class="detail-filepath">${esc(item.path)}</p>`;
}

function openModal(title, body, submitText, onSubmit, options={}){
  const modal=$('#modal');if(!modal.open)lastFocused=document.activeElement;
  modal.classList.toggle('wide',!!options.wide);
  $('#modal-content').innerHTML=`<form id="modal-form"><header class="modal-header"><h2>${esc(title)}</h2><button type="button" class="icon-button" data-action="close-modal" aria-label="关闭弹窗">${icon('close')}</button></header><div class="modal-body">${body}<div id="modal-error" class="form-error hidden" role="alert"></div></div><footer class="modal-footer"><button type="button" class="button soft" data-action="close-modal">${options.cancelText||'取消'}</button>${submitText?`<button type="submit" class="button ${options.danger?'danger':'primary'}">${esc(submitText)}</button>`:''}</footer></form>`;
  $('#modal-form').onsubmit=async event=>{event.preventDefault();const button=$('button[type=submit]',$('#modal'));button.disabled=true;$('#modal-error').classList.add('hidden');try{await onSubmit(new FormData(event.currentTarget));}catch(error){if($('#modal-error')){$('#modal-error').textContent=error.message;$('#modal-error').classList.remove('hidden');}}finally{if(button.isConnected)button.disabled=false;}};
  if(!modal.open)modal.showModal();
  const focus=$('input:not([type=checkbox]), textarea, select',modal);if(focus)setTimeout(()=>focus.focus(),30);
}
function closeModal(){if($('#modal').open)$('#modal').close();if(lastFocused?.isConnected)lastFocused.focus();}
function openFolders(){
  openModal('壁纸文件夹',`<p class="modal-description">文件保存完成后，会自动出现在图库。支持子文件夹；停止同步仅移除目录监听。</p><div class="folder-list">${state.folders.map(f=>`<div class="folder-row">${icon('folder')}<div><strong>${esc(f.path)}</strong><small>${f.exists?'自动同步中 · 包含子文件夹':'目录暂不可用，请检查连接'}</small></div><button type="button" class="text-button" data-action="remove-folder" data-id="${esc(f.id)}">停止同步</button></div>`).join('')||'<p class="modal-description">还没有添加文件夹。</p>'}</div><label class="form-field">添加已有文件夹<div class="field-with-button"><input name="path" id="folder-path" placeholder="例如 E:\\壁纸收藏" required autocomplete="off"><button type="button" class="button soft" data-action="browse-folder">${icon('folder')}浏览</button></div><small>添加目录后，壁纸保留在原来的位置。扫描与缩略图生成可能需要片刻。</small></label>`,'添加并同步',async form=>{const path=String(form.get('path')||'').trim();if(!path)throw new Error('请先填写文件夹路径。');await mutate('/api/folders',{path},'文件夹已加入，正在整理壁纸。');openFolders();});
}
async function browseFolder(){if(window.pywebview?.api?.choose_folder){const path=await window.pywebview.api.choose_folder();if(path&&$('#folder-path'))$('#folder-path').value=path;}else{toast('当前为浏览器预览，请在输入框中粘贴文件夹的完整路径。');$('#folder-path')?.focus();}}
function newAlbum(){openModal('新建专辑','<p class="modal-description">为一组喜欢的画面，起一个温柔的名字。</p><label class="form-field">专辑名称<input name="name" placeholder="例如：雨天的小小治愈" maxlength="80" required></label>','创建专辑',async form=>{await mutate('/api/albums',{name:String(form.get('name')).trim()},'专辑已经为你建好啦。');closeModal();});}
function deleteAlbum(id){const album=state.albums.find(a=>a.id===id);if(!album)return;openModal('删除专辑',`<p class="modal-description">删除「${esc(album.name)}」后，壁纸文件和其他专辑都会保留。</p>`,'删除专辑',async()=>{await mutate('/api/albums/delete',{id});closeModal();navigate('all');toast('专辑已删除，壁纸仍在图库中。');},{danger:true});}
function editItem(id){const item=byId(id);if(!item)return;openModal('编辑壁纸信息',`<p class="modal-description">整理自己的收藏。显示名称与标签会保存在图库中，原文件名不变。</p><label class="form-field">显示名称<input name="title" value="${esc(item.title)}" required maxlength="200"></label><div class="form-row"><label class="form-field">处理 / 版本标记<input name="version_label" value="${esc(item.version_label)}" placeholder="例如：原图、高清版、桌面裁切" maxlength="80"></label><label class="form-field">标签<input name="tags" value="${esc((item.tags||[]).join('，'))}" placeholder="蕾姆，雨天，治愈"><small>用逗号分隔多个标签</small></label></div><label class="form-field">来源链接或说明<input name="source" value="${esc(item.source)}" placeholder="可选，记录作品来源" maxlength="2000"></label><label class="form-field">小记<textarea name="notes" maxlength="10000" placeholder="记录处理方式、画面细节或喜欢它的理由…">${esc(item.notes)}</textarea></label>`,'保存信息',async form=>{await mutate('/api/items/update',{ids:[id],title:String(form.get('title')).trim(),version_label:String(form.get('version_label')).trim(),tags:parseTags(String(form.get('tags'))),source:String(form.get('source')).trim(),notes:String(form.get('notes')).trim()},'已经帮你收好啦。');closeModal();});}
function editTags(ids){openModal('批量整理标签',`<p class="modal-description">为选中的 ${ids.length} 张壁纸整理标签。</p><label class="form-field">操作<select name="mode"><option value="add">追加标签（保留已有标签）</option><option value="remove">移除指定标签</option><option value="replace">替换全部标签</option></select></label><label class="form-field">标签<input name="tags" placeholder="用逗号分隔，例如：蕾姆，清凉，夏日"><small>选择替换并留空，可以清空这些壁纸的标签。</small></label>`,'保存标签',async form=>{const tags=parseTags(String(form.get('tags'))),mode=form.get('mode');for(const id of ids){const item=byId(id);if(!item)continue;const next=mode==='replace'?tags:mode==='remove'?item.tags.filter(t=>!tags.includes(t)):[...new Set([...(item.tags||[]),...tags])];await api('/api/items/update',{ids:[id],tags:next});}await refresh(true);if(selectedId)renderDetail();closeModal();toast('标签已经整理好啦。');});}
function editAlbums(ids){openModal(ids.length===1?'加入专辑':'批量整理专辑',`<p class="modal-description">${ids.length===1?'一张壁纸可以同时属于多个专辑，无须复制文件。':`整理选中的 ${ids.length} 张壁纸所属的专辑。`}</p>${state.albums.length?`<label class="form-field">操作<select name="mode"><option value="add">加入所选专辑</option><option value="remove">从所选专辑移除</option><option value="replace">替换所属专辑</option></select></label><div class="album-checks">${state.albums.map(a=>`<label class="album-check"><input type="checkbox" name="albums" value="${esc(a.id)}">${icon('album')}<span>${esc(a.name)}</span><small>${a.count||0} 张</small></label>`).join('')}</div>`:'<p class="modal-description">还没有专辑，先给喜欢的风景建一个家吧。</p><button type="button" class="button soft" data-action="new-album">新建专辑</button>'}`,state.albums.length?'保存专辑':null,async form=>{const albums=form.getAll('albums'),mode=form.get('mode');for(const id of ids){const item=byId(id);if(!item)continue;const next=mode==='replace'?albums:mode==='remove'?item.album_ids.filter(a=>!albums.includes(a)):[...new Set([...(item.album_ids||[]),...albums])];await api('/api/items/update',{ids:[id],album_ids:next});}await refresh(true);if(selectedId)renderDetail();closeModal();toast('专辑已经整理好啦。');});}
function groupItems(){const ids=[...selected];if(ids.length<2)return;openModal('合为一组作品版本',`<p class="modal-description">将 ${ids.length} 张图片关联为同一组作品。原图与成品仍是独立文件，可以随时移出版本组。</p><div class="file-summary">${ids.map(id=>esc(byId(id)?.title)).join('<br>')}</div><label class="form-field">作品组名称（可选）<input name="name" placeholder="例如：等雨停" maxlength="120"></label>`,'建立版本组',async form=>{await mutate('/api/groups',{ids,name:String(form.get('name')).trim()},'原图与成品已经放在一起啦。');closeModal();batchMode=false;selected.clear();renderBatch();renderGallery();showDetail(ids[0]);});}
function trashItems(ids){const items=ids.map(byId).filter(Boolean);if(!items.length)return;openModal('移入系统回收站',`<div class="danger-note">确定将这 ${items.length} 张壁纸移入 Windows 回收站？文件会从原文件夹中移走，可在系统回收站恢复。</div><div class="file-summary">${items.map(i=>esc(i.title)).join('<br>')}</div>`,'移入回收站',async()=>{const result=await mutate('/api/trash',{ids:items.map(i=>i.id)});if((result.trashed||[]).includes(selectedId))closeDetail();selected=new Set([...selected].filter(id=>!(result.trashed||[]).includes(id)));closeModal();renderBatch();const errors=result.errors||[];toast(errors.length?`已移入 ${result.trashed?.length||0} 张；部分文件未完成：${errors.map(e=>typeof e==='string'?e:e.error||e.message||'无法移动').join('；')}`:`已将 ${result.trashed?.length||items.length} 张壁纸移入回收站。`,!!errors.length);},{danger:true});}
let applying=false;
async function saveDesktopMode(mode){
  if(!modes[mode])return;
  const previous=desktopMode;
  desktopMode=mode; $('#desktop-mode-default').value=mode;
  try{await api('/api/preferences',{display_mode:mode});}
  catch(error){desktopMode=previous;$('#desktop-mode-default').value=previous;if($('#desktop-mode'))$('#desktop-mode').value=previous;resizeDesktop();toast(error.message,true);}
}
async function applyDialog(id, mode=desktopMode){
  if(applying)return;
  const item=byId(id);if(!available(item))return toast('文件暂不可用，请检查原文件。',true);
  applying=true;
  const buttons=$$('[data-action="apply-dialog"]');buttons.forEach(b=>b.disabled=true);
  try{await mutate('/api/apply',{id,mode},`已设为桌面 · ${modes[mode]}`);}
  catch(error){toast(error.message||'设置桌面失败，请重试。',true);}
  finally{applying=false;buttons.forEach(b=>b.disabled=false);}
}
async function copyPath(id){const item=byId(id);if(!item)return;try{if(window.pywebview?.api?.copy_text){const result=await window.pywebview.api.copy_text(item.path);if(result?.ok===false)throw new Error('复制未完成');}else if(navigator.clipboard?.writeText)await navigator.clipboard.writeText(item.path);else throw new Error('需要手动复制');toast('文件路径已复制。');}catch(_){openModal('复制文件路径',`<p class="modal-description">选中下方完整路径，按 Ctrl + C 复制。</p><label class="form-field">文件路径<input value="${esc(item.path)}" readonly id="copy-path"></label>`,null,null,{cancelText:'完成'});setTimeout(()=>$('#copy-path')?.select(),40);}}

function openViewer(id){if(!available(byId(id)))return toast('文件暂不可用，请检查原文件。',true);viewerIds=visibleItems.filter(available).map(i=>i.id);if(!viewerIds.includes(id))viewerIds.unshift(id);viewerIndex=viewerIds.indexOf(id);viewerId=id;viewerMode='image';renderViewer();}
function viewerShell(title,subtitle,toolbar,stage,footer){$('#viewer-content').innerHTML=`<header class="viewer-header"><div class="viewer-heading"><h2>${esc(title)}</h2><small>${esc(subtitle)}</small></div><div class="viewer-toolbar">${toolbar}<button class="icon-button" data-action="close-viewer" aria-label="关闭预览" title="关闭（Esc）">${icon('close')}</button></div></header>${stage}<footer class="viewer-footer">${footer}</footer>`;if(!$('#viewer').open)$('#viewer').showModal();}
function renderViewer(){const item=byId(viewerId);if(!item)return;zoom=1;panX=0;panY=0;viewerShell(item.title,`${item.width} × ${item.height} · ${sizeText(item.size)} · ${viewerIndex+1} / ${viewerIds.length}`,`<button class="icon-button" data-action="zoom-out" aria-label="缩小" title="缩小">${icon('minus')}</button><span class="zoom-readout" id="zoom-readout">适应</span><button class="icon-button" data-action="zoom-in" aria-label="放大" title="放大">${icon('plus')}</button><button class="button soft" data-action="zoom-100">100%</button><button class="button soft" data-action="zoom-fit">适应</button><button class="icon-button" data-action="viewer-theme" aria-label="切换预览底色" title="切换预览底色">${icon('sun')}</button>`,`<div id="image-stage" class="viewer-stage"><img id="viewer-image" class="viewer-image" src="${media(item)}" alt="${esc(item.title)}"><button class="viewer-arrow prev" data-action="previous" aria-label="上一张" ${viewerIds.length<2?'disabled':''}>${icon('left')}</button><button class="viewer-arrow next" data-action="next" aria-label="下一张" ${viewerIds.length<2?'disabled':''}>${icon('chevron')}</button></div>`,`<span class="viewer-hint">← → 切换 · 滚轮缩放 · 放大后拖动检查细节 · Esc 返回</span><div class="viewer-bottom-actions"><button class="button soft" data-action="favorite" data-id="${esc(item.id)}">${icon('heart')}${item.favorite?'已收藏':'收藏'}</button><button class="button soft" data-action="simulate" data-id="${esc(item.id)}">${icon('monitor')}桌面模拟</button><button class="button primary" data-action="apply-dialog" data-id="${esc(item.id)}">设为桌面</button></div>`);
  requestAnimationFrame(()=>fitImage());const image=$('#viewer-image');image.onload=()=>fitImage();image.onerror=()=>toast('图片暂时无法读取，请检查文件是否仍在原目录。',true);
  const stage=$('#image-stage');stage.addEventListener('wheel',e=>{e.preventDefault();setZoom(zoom*(e.deltaY<0?1.15:1/1.15));},{passive:false});
  let drag=null;stage.addEventListener('pointerdown',e=>{if(e.target.closest('button')||zoom<=fitZoom+.001)return;drag={x:e.clientX,y:e.clientY,px:panX,py:panY};stage.setPointerCapture(e.pointerId);stage.classList.add('dragging');});stage.addEventListener('pointermove',e=>{if(!drag)return;panX=drag.px+e.clientX-drag.x;panY=drag.py+e.clientY-drag.y;positionImage();});const end=()=>{drag=null;stage.classList.remove('dragging');};stage.addEventListener('pointerup',end);stage.addEventListener('pointercancel',end);
}
function fitImage(){const stage=$('#image-stage'),item=byId(viewerId);if(!stage||!item)return;fitZoom=Math.min((stage.clientWidth-60)/item.width,(stage.clientHeight-32)/item.height,1);zoom=fitZoom;panX=panY=0;positionImage();}
function setZoom(value){zoom=Math.max(.03,Math.min(8,value));if(zoom<=fitZoom+.001)panX=panY=0;positionImage();}
function positionImage(){const img=$('#viewer-image'),stage=$('#image-stage'),item=byId(viewerId);if(!img||!stage||!item)return;const limitX=Math.max(0,(item.width*zoom-stage.clientWidth)/2)+60,limitY=Math.max(0,(item.height*zoom-stage.clientHeight)/2)+60;panX=Math.min(limitX,Math.max(-limitX,panX));panY=Math.min(limitY,Math.max(-limitY,panY));img.style.width=`${item.width*zoom}px`;img.style.height=`${item.height*zoom}px`;img.style.transform=`translate(${panX}px,${panY}px)`;$('#zoom-readout').textContent=`${Math.round(zoom*100)}%`;stage.classList.toggle('zoomed',zoom>fitZoom+.001);}
function stepViewer(delta){if(viewerMode!=='image'||viewerIds.length<2)return;viewerIndex=(viewerIndex+delta+viewerIds.length)%viewerIds.length;viewerId=viewerIds[viewerIndex];renderViewer();}
function closeViewer(){if($('#viewer').open)$('#viewer').close();if(selectedId)renderDetail();}
function openCompare(ids){const items=ids.map(byId).filter(available);if(items.length<2)return toast('至少需要两张可读取的图片才能对比。',true);viewerMode='compare';compareIds=items.map(i=>i.id);const options=(chosen)=>items.map(i=>`<option value="${esc(i.id)}" ${chosen===i.id?'selected':''}>${esc(i.version_label?i.version_label+' · '+i.title:i.title)}</option>`).join('');viewerShell('作品版本对比','移动中间分隔线，检查原图与处理版本的细节。',`<span class="viewer-check">左侧</span><select id="compare-left" class="compare-select" aria-label="左侧对比版本">${options(items[0].id)}</select><span class="viewer-check">右侧</span><select id="compare-right" class="compare-select" aria-label="右侧对比版本">${options(items[1].id)}</select>`,`<div class="viewer-stage"><div class="compare-stage" id="compare-stage"><img id="compare-after" class="compare-image" src="${media(items[1])}" alt="右侧版本"><img id="compare-before" class="compare-image before" src="${media(items[0])}" alt="左侧版本"><span class="compare-caption left" id="compare-label-left"></span><span class="compare-caption right" id="compare-label-right"></span><div class="compare-line"></div><input class="compare-range" id="compare-range" type="range" min="0" max="100" value="50" aria-label="对比分隔线位置"></div></div>`,`<span class="viewer-hint">图片完整适应画布；不同比例会保留空白。滑块支持键盘方向键。</span><button class="button soft" data-action="compare-reset">分隔线居中</button>`);
  $('#compare-range').oninput=e=>$('#compare-stage').style.setProperty('--split',e.target.value+'%');$('#compare-left').onchange=updateCompare;$('#compare-right').onchange=updateCompare;updateCompare();
}
function updateCompare(){const left=byId($('#compare-left').value),right=byId($('#compare-right').value);$('#compare-before').src=media(left);$('#compare-after').src=media(right);$('#compare-label-left').textContent=`${left.version_label||left.title} · ${left.width} × ${left.height}`;$('#compare-label-right').textContent=`${right.version_label||right.title} · ${right.width} × ${right.height}`;}
function openSimulator(id){const item=byId(id);if(!available(item))return;viewerId=id;viewerMode='desktop';viewerShell('桌面效果模拟',`${item.title} · ${state.screen.width} × ${state.screen.height} 屏幕`, `<label class="viewer-check"><input type="checkbox" id="show-icons" checked>示例图标</label><label class="viewer-check"><input type="checkbox" id="show-taskbar" checked>任务栏</label><select class="mode-select" id="desktop-mode" aria-label="壁纸适应方式">${Object.entries(modes).map(([key,text])=>`<option value="${key}" ${desktopMode===key?'selected':''}>${text}</option>`).join('')}</select>`,`<div id="desktop-stage" class="viewer-stage desktop-stage"><div id="desktop-screen" class="desktop-screen"><div id="desktop-icons" class="desktop-icons"><div class="desktop-icon">${icon('monitor')}此电脑</div><div class="desktop-icon">${icon('trash')}回收站</div><div class="desktop-icon">${icon('folder')}我的文件</div></div><div id="desktop-taskbar" class="desktop-taskbar">${icon('grid')}${icon('search')}${icon('folder')}${icon('image')}<span class="desktop-clock">12:00<br>桌面效果模拟</span></div></div></div>`,`<span class="viewer-hint">图标和任务栏为效果示意。设为桌面后，以 Windows 实际显示为准。</span><div class="viewer-bottom-actions"><button class="button soft" data-action="preview" data-id="${esc(id)}">${icon('expand')}查看原图</button><button class="button primary" data-action="apply-dialog" data-id="${esc(id)}">${icon('monitor')}按此方式设为桌面</button></div>`);
  $('#desktop-screen').style.backgroundImage=`url("${media(item)}")`;$('#desktop-mode').onchange=e=>{saveDesktopMode(e.target.value);resizeDesktop();};$('#show-icons').onchange=e=>$('#desktop-icons').classList.toggle('hidden',!e.target.checked);$('#show-taskbar').onchange=e=>$('#desktop-taskbar').classList.toggle('hidden',!e.target.checked);requestAnimationFrame(resizeDesktop);
}
function resizeDesktop(){const area=$('#desktop-stage'),screen=$('#desktop-screen'),item=byId(viewerId);if(!area||!screen||!item)return;const styles=getComputedStyle(area),width=area.clientWidth-parseFloat(styles.paddingLeft)-parseFloat(styles.paddingRight),height=area.clientHeight-parseFloat(styles.paddingTop)-parseFloat(styles.paddingBottom),scale=Math.min(width/state.screen.width,height/state.screen.height);screen.style.width=`${state.screen.width*scale}px`;screen.style.height=`${state.screen.height*scale}px`;screen.style.backgroundRepeat=desktopMode==='tile'?'repeat':'no-repeat';screen.style.backgroundSize=desktopMode==='fill'?'cover':desktopMode==='fit'?'contain':desktopMode==='stretch'?'100% 100%':`${item.width*scale}px ${item.height*scale}px`;}

const actions={
  navigate:el=>navigate(el.dataset.view),home:()=>navigate('all'),retry:()=>refresh(true),folders:openFolders,'browse-folder':browseFolder,
  'remove-folder':el=>{const folder=state.folders.find(f=>f.id===el.dataset.id);if(!folder)return;openModal('停止同步此文件夹',`<p class="modal-description">${esc(folder.path)}</p><p class="modal-description">原文件会保留；这个目录的新文件将不再自动入库。</p>`,'停止同步',async()=>{await mutate('/api/folders/remove',{id:folder.id},'已停止同步，原文件没有移动。');openFolders();});},
  scan:async el=>{el.disabled=true;try{await api('/api/scan',{});toast('正在检查文件夹，新壁纸稍后自动出现。');await refresh(true);}finally{el.disabled=false;}},
  filters:()=>{const panel=$('#filter-panel');panel.classList.toggle('hidden');$('#filter-toggle').setAttribute('aria-expanded',String(!panel.classList.contains('hidden')));},'reset-filters':resetFilters,
  batch:()=>{batchMode=!batchMode;if(!batchMode)selected.clear();renderGallery();renderBatch();},select:el=>selectItem(el.dataset.id),'select-all':()=>{visibleItems.forEach(i=>selected.add(i.id));renderGallery();renderBatch();},
  favorite:async el=>{const item=byId(el.dataset.id);if(!item)return;await mutate('/api/items/update',{ids:[item.id],favorite:!item.favorite},item.favorite?'已取消收藏。':'这份心动已经收好啦。');if($('#viewer').open&&viewerMode==='image'){const button=$('[data-action="favorite"]',$('#viewer'));if(button)button.innerHTML=`${icon('heart')}${byId(item.id)?.favorite?'已收藏':'收藏'}`;}},
  reviewed:async el=>{const item=byId(el.dataset.id);if(item)await mutate('/api/items/update',{ids:[item.id],reviewed:!item.reviewed},item.reviewed?'已重新放回待挑选。':'已标记看过啦。');},
  'batch-favorite':()=>mutate('/api/items/update',{ids:[...selected],favorite:true},'选中的壁纸已加入收藏。'),
  'batch-reviewed':()=>mutate('/api/items/update',{ids:[...selected],reviewed:true},'选中的壁纸已标记看过。'),
  'batch-tags':()=>editTags([...selected]),
  group:groupItems,ungroup:el=>mutate('/api/items/update',{ids:[el.dataset.id],group_id:null},'此图已移出版本组。'),
  'batch-compare':()=>openCompare([...selected]),'compare-group':el=>{const item=byId(el.dataset.id);if(item)openCompare(state.items.filter(i=>i.group_id===item.group_id).map(i=>i.id));},
  detail:el=>showDetail(el.dataset.id),'close-detail':closeDetail,edit:el=>editItem(el.dataset.id),
  preview:el=>openViewer(el.dataset.id),simulate:el=>openSimulator(el.dataset.id),'apply-dialog':el=>applyDialog(el.dataset.id,el.dataset.mode||desktopMode),
  reveal:el=>mutate('/api/reveal',{id:el.dataset.id},'已在资源管理器中显示。',false),copy:el=>copyPath(el.dataset.id),trash:el=>trashItems([el.dataset.id]),'batch-trash':()=>trashItems([...selected]),
  'close-modal':closeModal,'close-viewer':closeViewer,previous:()=>stepViewer(-1),next:()=>stepViewer(1),'zoom-in':()=>setZoom(zoom*1.25),'zoom-out':()=>setZoom(zoom/1.25),'zoom-100':()=>setZoom(1),'zoom-fit':fitImage,'viewer-theme':()=>$('#image-stage')?.classList.toggle('light'),
  'compare-reset':()=>{$('#compare-range').value=50;$('#compare-stage').style.setProperty('--split','50%');},
  random:()=>{let items=filterItems().items.filter(available);if(!items.length)return toast('这里还没有可挑选的壁纸，先添加一些喜欢的画面吧。');const recent=new Set(state.history.slice(0,5).map(h=>h.item_id));const fresh=items.filter(i=>!recent.has(i.id));if(fresh.length)items=fresh;const item=items[Math.floor(Math.random()*items.length)];showDetail(item.id);toast('今天，和这片风景相处一下吧。');},
};
document.addEventListener('click',async event=>{const target=event.target.closest('[data-action]');if(target){event.preventDefault();event.stopPropagation();if(target.disabled)return;try{await actions[target.dataset.action]?.(target);}catch(error){toast(error.message||'操作没有完成，请重试。',true);}return;}const card=event.target.closest('[data-card]');if(card){if(batchMode||event.ctrlKey||event.metaKey)selectItem(card.dataset.card);else showDetail(card.dataset.card);}});
$('#gallery').addEventListener('dblclick',event=>{if(event.target.closest('button'))return;const card=event.target.closest('[data-card]');if(card&&!batchMode)openViewer(card.dataset.card);});
$('.brand').onclick=e=>{e.preventDefault();navigate('all');};
let searchTimer;$('#search').addEventListener('input',()=>{clearTimeout(searchTimer);searchTimer=setTimeout(renderGallery,120);});
for(const id of ['orientation','resolution','ratio','folder-filter','sort','collapse-groups'])$('#'+id).addEventListener('change',renderGallery);
$('#thumb-size').addEventListener('input',e=>{document.documentElement.style.setProperty('--thumb',e.target.value+'px');$('#gallery').classList.add('custom-size');try{localStorage.setItem('rem-gallery-size',e.target.value);}catch(_){}});
try{const stored=Number(localStorage.getItem('rem-gallery-size'));if(stored>=200&&stored<=370){$('#thumb-size').value=stored;document.documentElement.style.setProperty('--thumb',stored+'px');$('#gallery').classList.add('custom-size');}}catch(_){}
$('#desktop-mode-default').addEventListener('change',e=>saveDesktopMode(e.target.value));
$('#modal').addEventListener('click',e=>{if(e.target===$('#modal')){const rect=$('#modal').getBoundingClientRect();if(e.clientX<rect.left||e.clientX>rect.right||e.clientY<rect.top||e.clientY>rect.bottom)closeModal();}});
$('#viewer').addEventListener('cancel',()=>{if(selectedId)renderDetail();});
document.addEventListener('keydown',event=>{
  if($('#modal').open)return;
  const typing=event.target.matches('input,textarea,select,[contenteditable=true]');
  if($('#viewer').open){if(typing)return;if(event.key==='ArrowLeft'){event.preventDefault();stepViewer(-1);}if(event.key==='ArrowRight'){event.preventDefault();stepViewer(1);}if(event.key==='0'&&viewerMode==='image'){event.preventDefault();fitImage();}return;}
  if(typing)return;
  if(event.key==='/'){event.preventDefault();$('#search').focus();}
  if(event.key==='Escape'){if(batchMode){batchMode=false;selected.clear();renderGallery();renderBatch();}else closeDetail();}
  const focused=event.target.closest('[data-card]');
  if((event.key===' '||event.key==='Enter')&&(focused||selectedId)){event.preventDefault();const id=focused?.dataset.card||selectedId;if(event.key==='Enter'&&batchMode)selectItem(id);else openViewer(id);}
  if((event.key==='ArrowLeft'||event.key==='ArrowRight')&&selectedId&&visibleItems.length){event.preventDefault();let index=visibleItems.findIndex(i=>i.id===selectedId);index=(index+(event.key==='ArrowLeft'?-1:1)+visibleItems.length)%visibleItems.length;showDetail(visibleItems[index].id);const card=$$('[data-card]').find(c=>c.dataset.card===selectedId);card?.scrollIntoView({block:'nearest',behavior:'auto'});}
});
window.addEventListener('resize',()=>{if(!$('#viewer').open)return;if(viewerMode==='image')fitImage();if(viewerMode==='desktop')resizeDesktop();});
$('#gallery').innerHTML=Array.from({length:6},()=>'<div class="skeleton" aria-hidden="true"></div>').join('');
refresh();setInterval(()=>refresh(),4000);
