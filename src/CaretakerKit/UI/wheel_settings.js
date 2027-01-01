// The editor previews a draft. The HUD reads the saved layout.
(() => {
  const styles = `
    #ck-frame[data-mode=settings] #ck-direction-lab {min-height:100%;box-sizing:border-box;display:flex;flex-direction:column;}
    #ck-frame[data-mode=settings] .ck-panel {flex:1 0 auto;display:flex;flex-direction:column;}
    #ck-frame[data-mode=settings] .ck-stage {flex:1 0 auto;display:grid;align-content:center;}
    #ck-direction-lab .ck-back, #ck-direction-lab .ck-edit button, #ck-direction-lab .ck-edit select,
    #ck-direction-lab .ck-edit input, #ck-direction-lab .ck-edit-slot, #ck-direction-lab .ck-pointer-mode select {
      font:inherit;color:var(--ck-ink);background:var(--edit-button);border:1px solid var(--edit-edge);border-radius:4px;padding:5px 10px;
    }
    #ck-direction-lab .ck-back {margin-left:auto;box-sizing:border-box;height:24px;padding:0 10px;line-height:22px;}
    #ck-direction-lab .ck-transaction {display:flex;gap:6px;margin-left:auto;flex-wrap:wrap;justify-content:flex-end}
    #ck-direction-lab .ck-transaction button {margin-left:0;height:auto;min-height:28px}
    #ck-direction-lab .ck-transaction .ck-ok {background:var(--ck-gold);color:var(--edit-primary-text);border-color:var(--ck-gold);font-weight:650}
    #ck-direction-lab .ck-transaction button:disabled {opacity:.45;cursor:default}
    #ck-direction-lab .ck-dirty {color:var(--ck-gold);font-size:13px;margin-top:4px}
    #ck-direction-lab [data-changed="true"] {outline:1px solid var(--ck-gold);outline-offset:2px;border-radius:4px}
    #ck-direction-lab .ck-edit {position:absolute;z-index:3;left:50%;top:50%;transform:translate(-50%,-50%);
      width:min(390px,96%);padding:15px;background:var(--edit-panel);border:1px solid var(--ck-cyan);border-radius:6px;
      box-shadow:0 8px 28px #091414c9;display:grid;gap:9px;}
    #ck-direction-lab .ck-edit[hidden] {display:none}
    #ck-direction-lab .ck-edit-head, #ck-direction-lab .ck-color, #ck-direction-lab .ck-edit-field {display:flex;align-items:center;gap:7px;}
    #ck-direction-lab .ck-edit-head {justify-content:space-between;}
    #ck-direction-lab .ck-edit-field {align-items:stretch;flex-direction:column;}
    #ck-direction-lab .ck-edit select {width:100%;}
    #ck-direction-lab .ck-edit input {width:96px;font-family:Consolas,monospace;}
    #ck-direction-lab .ck-edit button, #ck-direction-lab .ck-edit-slot, #ck-direction-lab .ck-back {cursor:pointer;}
    #ck-direction-lab .ck-edit button:hover, #ck-direction-lab .ck-edit-slot:hover, #ck-direction-lab .ck-back:hover {background:var(--edit-hover);}
    #ck-direction-lab .ck-paints {display:flex;gap:7px;align-items:center;flex-wrap:wrap;}
    #ck-direction-lab .ck-paints button {border-radius:50%;width:25px;height:25px;padding:0;border:1px solid var(--swatch-edge);}
    #ck-direction-lab .ck-paints button[aria-pressed=true] {outline:2px solid var(--ck-gold);outline-offset:1px;}
    #ck-direction-lab .ck-result {font-size:12px;color:var(--ck-gold);min-height:0;}
    #ck-direction-lab .ck-editor-hint {margin:0;font-size:12px;color:var(--ck-dim);}
    #ck-direction-lab .ck-color {flex-wrap:wrap;}
    #ck-direction-lab .ck-pointer-mode, #ck-direction-lab .ck-layout-tools {
      display:flex;align-items:center;gap:8px;flex-wrap:wrap;
    }
    #ck-direction-lab .ck-layout-tools {margin-top:10px;}
    #ck-direction-lab .ck-layout-tools input {min-width:105px;width:145px;max-width:100%;}
    #ck-direction-lab .ck-layout-tools button:disabled {opacity:.45;cursor:default;}
    #ck-direction-lab :is(.ck-layout-tools,.ck-footer) select,
    #ck-direction-lab .ck-layout-tools input {
      font:inherit;color:var(--ck-ink);background:var(--edit-button);border:1px solid var(--edit-edge);border-radius:4px;padding:5px 8px;
    }
    #ck-direction-lab .ck-result:empty {display:none;}
    #ck-direction-lab .ck-wheel [data-cell], #ck-direction-lab .ck-wheel [data-label] {cursor:pointer;}
    #ck-direction-lab .ck-tray {margin-top:10px;padding:9px 12px;color:var(--ck-ink);background:var(--edit-panel);
      border:1px solid var(--tray-edge);border-radius:5px;}
    #ck-direction-lab .ck-tray-head {display:flex;align-items:baseline;gap:4px 12px;flex-wrap:wrap;}
    #ck-direction-lab .ck-tray h3 {margin:0;font:600 15px/1.3 "Segoe UI",Arial,sans-serif;}
    #ck-direction-lab .ck-tray-note {position:relative;display:grid;min-width:0;max-width:100%;}
    #ck-direction-lab .ck-tray-hint, #ck-direction-lab .ck-tray-return {grid-area:1/1;font-size:12px;color:var(--ck-dim);}
    #ck-direction-lab .ck-tray-return {visibility:hidden;color:var(--tray-label);font-weight:600;}
    #ck-direction-lab .ck-tray-list {display:flex;flex-wrap:wrap;gap:5px;align-content:flex-start;overflow:auto;
      min-height:30px;max-height:65px;margin-top:6px;scrollbar-width:thin;scrollbar-color:var(--tray-scroll) var(--tray-gutter);}
    #ck-direction-lab .ck-tray-chip {display:inline-flex;align-items:center;gap:6px;max-width:100%;min-width:0;
      padding:4px 8px 4px 3px;min-height:28px;color:var(--ck-ink);background:var(--chip);border:1px solid var(--wheel-border);
      border-radius:4px;font:inherit;cursor:grab;touch-action:pan-y;user-select:none;}
    #ck-direction-lab .ck-grip {display:grid;place-items:center;align-self:stretch;width:17px;color:var(--grip);touch-action:none;}
    #ck-direction-lab .ck-chip-name {overflow:hidden;text-overflow:ellipsis;white-space:nowrap;}
    #ck-direction-lab .ck-chip-mark, .ck-drag-ghost .ck-chip-mark {flex:none;padding:1px 5px;min-width:23px;
      text-align:center;border-radius:3px;font-weight:650;}
    #ck-direction-lab .ck-tray-empty {color:var(--ck-dim);align-self:center;font-size:12px;}
    #ck-direction-lab .ck-wheel [data-cell], #ck-direction-lab .ck-wheel [data-label] {touch-action:none;}
    #ck-direction-lab.ck-dragging, #ck-direction-lab.ck-dragging * {cursor:grabbing;}
    #ck-direction-lab .ck-tray[data-drop-ready] {
      background:var(--tray-ready);border-color:var(--ck-cyan);
      box-shadow:inset 0 0 0 1px var(--ck-cyan),0 0 10px var(--tray-glow);
    }
    #ck-direction-lab .ck-tray[data-drop-ready] .ck-tray-hint {visibility:hidden;}
    #ck-direction-lab .ck-tray[data-drop-ready]:not([data-drop]) .ck-tray-return {visibility:visible;}
    @media (prefers-reduced-motion: no-preference) {
      #ck-direction-lab .ck-tray[data-drop-ready]:not([data-drop]) {
        animation:ck-tray-border 1250ms ease-in-out infinite alternate;
      }
    }
    @keyframes ck-tray-border {
      to {border-color:var(--ck-gold);box-shadow:inset 0 0 0 1px var(--ck-gold),0 0 15px var(--target-glow);}
    }
    #ck-direction-lab .ck-tray[data-drop] {
      background:var(--tray-target);border-color:var(--ck-gold);
      box-shadow:inset 0 0 0 2px var(--ck-gold),0 0 14px var(--target-glow);
    }
    #ck-direction-lab .ck-tray[data-drop] .ck-tray-empty {visibility:hidden;}
    #ck-direction-lab .ck-tray-preview {position:absolute;left:0;top:50%;transform:translateY(-50%);display:inline-flex;
      align-items:center;gap:6px;max-width:100%;padding:2px 7px;border:1px dashed var(--ck-gold);
      border-radius:3px;color:var(--ck-gold);font-size:12px;pointer-events:none;}
    #ck-direction-lab .ck-tray-chip[data-drag-source] {border:1px dashed var(--drag-line);background:var(--drag-source);}
    #ck-direction-lab .ck-tray-chip[data-drag-source] > * {opacity:.32;}
    #ck-direction-lab .ck-edit [hidden] {display:none;}
    .ck-drag-ghost {position:fixed;z-index:10;pointer-events:none;display:inline-flex;align-items:center;gap:6px;
      box-sizing:border-box;max-width:min(290px,90vw);padding:3px 7px 3px 4px;border-radius:5px;
      border:1px solid var(--drag-edge);color:var(--ck-ink);background:var(--drag-bg);box-shadow:0 3px 12px #071012bd;
      font:600 12px/1.35 "Segoe UI",Arial,sans-serif;user-select:none;}
    .ck-drag-ghost .ck-chip-name {overflow:hidden;text-overflow:ellipsis;white-space:nowrap;}
    .ck-drag-ghost[hidden], #ck-direction-lab .ck-tray-preview[hidden] {display:none;}
  `;
  function element(tag, text, className) {
    const node=document.createElement(tag);
    if (text) node.textContent=text;
    if (className) node.className=className;
    return node;
  }
  function button(text, callback, className) {
    const node=element('button',text,className);
    node.type='button';
    node.addEventListener('click',callback);
    return node;
  }
  const palette=[
    [ckText("Teal"),'#214847'],[ckText("Amber"),'#5C452B'],[ckText("Indigo"),'#353A53'],
    [ckText("Terracotta"),'#5C3631'],[ckText("Pine"),'#334C39'],[ckText("Graphite"),'#344149']
  ];
  window.ckSettingsMount=(root,send,initial)=>{
    if(root.dataset.editorMounted) return;
    root.dataset.editorMounted='1';
    document.head.appendChild(element('style',styles));
    let model=initial, editing=0, placementId=null, drag=null, suppressClick=false;
    let draftPointer;
    const position=()=>[model.size,editing,...(model.sets?[model.revision]:[])].join('/');
    const bar=root.querySelector('.ck-bar'), stage=root.querySelector('.ck-stage'), footer=root.querySelector('.ck-footer');
    const status=element('div','','ck-result');
    status.setAttribute('role','status');
    const dirty=element('div','','ck-dirty');
    dirty.setAttribute('role','status');
    const transaction=element('div','','ck-transaction');
    const revert=button(ckText("Revert"),()=>{
      draftPointer=undefined;
      syncPreferences();
      send('revert');
    },'ck-back');
    transaction.append(revert,button(ckText("Cancel"),()=>send('back'),'ck-back'),
      button(ckText('OK'),()=>send('apply',draftPointer??model.pointerMode??'sector'),'ck-back ck-ok'));
    bar.appendChild(transaction);
    const pointerLabel=element('label',ckText("Mouse selection"),'ck-pointer-mode');
    const pointer=element('select');
    pointer.append(option('sector',ckText("By direction")),option('labels',ckText("Label priority")));
    pointer.title=ckText("With label priority, hovering over a label selects its action. Elsewhere the direction determines the slot.");
    pointer.addEventListener('change',()=>{
      draftPointer=pointer.value;
      syncPreferences();
    });
    pointerLabel.appendChild(pointer);
    const controls=element('div','','ck-layout-tools');
    const setPicker=element('select'), pagePicker=element('select');
    setPicker.setAttribute('aria-label',ckText("Active set"));
    pagePicker.setAttribute('aria-label',ckText("Layout page"));
    const setName=element('input');
    setName.type='text';setName.maxLength=72;setName.placeholder=ckText("Set name");
    setName.setAttribute('aria-label',ckText("Set name"));
    const newSet=button(ckText("Create set"),()=>send('newSet',setName.value),'ck-edit-slot');
    const rename=button(ckText("Rename"),()=>send('renameSet',setName.value),'ck-edit-slot');
    const newPage=button(ckText("Add page"),()=>send('newPage'),'ck-edit-slot');
    setPicker.onchange=()=>send('set',setPicker.value);
    pagePicker.onchange=()=>send('page',pagePicker.value);
    controls.append(setPicker,setName,newSet,rename,pagePicker,newPage);
    root.querySelector('.ck-config').after(controls);
    const presentationLabel=element('label',ckText("In game"),'ck-pointer-mode');
    const presentation=element('select');
    presentation.append(option('wheel',ckText("Wheel")),option('list',ckText("List")));
    presentationLabel.append(presentation);
    presentation.onchange=()=>send('presentation',presentation.value);
    const launch=button(ckText("Assign slot"),()=>openEditor(editing||1),'ck-edit-slot');
    footer.replaceChildren(presentationLabel,pointerLabel,launch);
    footer.after(dirty,status);
    function syncPreferences() {
      if (draftPointer===(model.pointerMode??'sector')) draftPointer=undefined;
      presentation.value=model.presentation??'wheel';
      pointer.disabled=presentation.value==='list';
      pointer.value=draftPointer??model.pointerMode??'sector';
      pointerLabel.dataset.changed=String(draftPointer!==undefined);
      const changes=[];
      if (model.changedSize) changes.push(ckText("slot count"));
      if (draftPointer!==undefined) changes.push(ckText("mouse selection"));
      if (model.changedSlots) changes.push(ckText("assignments (")+model.changedSlots+')');
      if (model.changedColors) changes.push(ckText("colors (")+model.changedColors+')');
      if(model.changedLayout && !changes.length)changes.push(ckText("layout or view"));
      dirty.textContent=changes.length ? ckText("Changed · ")+changes.join(', ') : '';
      dirty.hidden=!changes.length;
      revert.disabled=!changes.length;
      root.querySelectorAll('[data-size]').forEach(control=>{
        control.dataset.changed=String(Boolean(model.changedSize) && Number(control.dataset.size)===model.size);
      });
    }
    const tray=element('section','','ck-tray');
    const trayHead=element('div','','ck-tray-head');
    const trayTitle=element('h3',ckText("Unassigned actions"));
    trayTitle.id='ck-tray-title';tray.setAttribute('aria-labelledby',trayTitle.id);
    const trayNote=element('div','','ck-tray-note'), incoming=element('span','','ck-tray-preview');
    incoming.hidden=true;incoming.setAttribute('aria-hidden','true');
    trayNote.append(
      element('span',ckText("Drag an action into a slot or return it here."),'ck-tray-hint'),
      element('span',ckText("Drop the action here."),'ck-tray-return'),
      incoming
    );
    trayHead.append(trayTitle,trayNote);
    const trayList=element('div','','ck-tray-list');
    tray.append(trayHead,trayList);
    status.after(tray);
    const ghost=element('div','','ck-drag-ghost');
    ghost.hidden=true;ghost.setAttribute('aria-hidden','true');document.body.appendChild(ghost);
    function writeBadge(node,action) {
      // Unreal paints Texture2D brushes over the wheel. The HTML chip carries the
      // author's short marker, or initials when the author supplied only a texture.
      const initials=action.label.trim().split(/\s+/).slice(0,2).map(word=>Array.from(word)[0]).join('');
      const mark=element('span',action.available===false?'—':action.text||initials||'·','ck-chip-mark');
      mark.style.backgroundColor=action.fill;mark.style.color=action.ink;
      mark.setAttribute('aria-hidden','true');
      node.replaceChildren(mark,element('span',action.label,'ck-chip-name'));
    }
    let trayKey;
    function fillTray() {
      const assigned=new Set(model.locations ? Object.keys(model.locations) : model.slots.map(slot=>slot.id));
      const free=model.catalog.filter(action=>!assigned.has(action.id));
      const key=JSON.stringify(free);
      if(key===trayKey)return;
      trayKey=key;
      const scroll=trayList.scrollTop;
      const focused=document.activeElement?.dataset.trayAction;
      const chips=free.map(action=>{
        const chip=button('',()=>openEditor(
          Math.max(1,model.slots.findIndex(slot=>!slot.id)+1),action.id),'ck-tray-chip');
        chip.dataset.trayAction=action.id;chip.title=action.label;chip.setAttribute('aria-label',action.label);
        writeBadge(chip,action);
        const grip=element('span','⠿','ck-grip');grip.setAttribute('aria-hidden','true');chip.prepend(grip);
        return chip;
      });
      trayList.replaceChildren(...(chips.length?chips:[element('span',ckText("No unassigned actions"),'ck-tray-empty')]));
      if(focused)chips.find(chip=>chip.dataset.trayAction===focused)?.focus({preventScroll:true});
      trayList.scrollTop=scroll;
    }
    const editor=element('section','','ck-edit');
    editor.hidden=true;
    editor.setAttribute('role','dialog');
    editor.setAttribute('aria-label',ckText("Slot assignment"));
    stage.appendChild(editor);
    const head=element('div','','ck-edit-head');
    const slotField=element('select');
    slotField.setAttribute('aria-label',ckText("Slot"));
    slotField.addEventListener('change',()=>openEditor(Number(slotField.value),placementId));
    const close=button(ckText("Done"),()=>closeEditor(true));
    head.append(slotField,close);
    const actionLabel=element('label',ckText("Action"),'ck-edit-field');
    const actionField=element('select');
    actionField.addEventListener('change',()=>send('assign',position(),actionField.value));
    actionLabel.appendChild(actionField);
    const colorLabel=element('label',ckText("Slot color"));
    const colors=element('div','','ck-paints');
    const choices=palette.map(([label,value])=>{
      const swatch=button('',()=>send('color',position(),value));
      swatch.setAttribute('aria-label',label);
      swatch.title=label;
      swatch.style.backgroundColor=value;
      colors.appendChild(swatch);
      return swatch;
    });
    const row=element('div','','ck-color');
    const hex=element('input');
    hex.id='ck-custom-color';hex.type='text';hex.maxLength=7;hex.spellcheck=false;
    colorLabel.htmlFor=hex.id;
    function commitColor() {
      const value=hex.value.trim().replace(/^#/,'');
      if(!/^[0-9a-f]{6}$/i.test(value)) {
        status.textContent=ckText("Enter a color in #RRGGBB format.");hex.focus();return;
      }
      send('color',position(),'#'+value.toUpperCase());
    }
    hex.addEventListener('keydown',event=>{if(event.key==='Enter'){event.preventDefault();commitColor();}});
    row.append(hex,button(ckText("Apply"),commitColor),button(ckText("Author color"),()=>send('color',position(),'')));
    const placementLabel=element('span');
    const placementButton=button(ckText("Place here"),()=>{
      if(placementId)send('transfer',[model.size,model.revision,0,editing].join('/'),placementId);
    });
    editor.append(head,placementLabel,placementButton,actionLabel,colorLabel,colors,row);
    function closeEditor(focus) {
      editing=0;placementId=null;editor.hidden=true;send('select',position());
      if(focus)launch.focus();
    }
    function openEditor(index,id=null) {
      if(!Number.isInteger(index)||index<1||index>model.size)return;
      editing=index;placementId=id;editor.hidden=false;status.textContent='';
      send('select',position());fillEditor();slotField.focus();
    }
    function option(value,text) {
      const item=element('option',text);item.value=value;return item;
    }
    function fillEditor() {
      if(!editing)return;
      const slot=model.slots[editing-1];
      const choice=placementId && model.catalog.find(action=>action.id===placementId);
      const confirmFocused=document.activeElement===placementButton;
      if(!choice || (model.locations ? model.locations[placementId] : model.slots.some(entry=>entry.id===placementId)))placementId=null;
      placementButton.hidden=placementLabel.hidden=!placementId;
      for(const control of [actionLabel,colorLabel,colors,row])control.hidden=!!placementId;
      close.textContent=placementId?ckText("Cancel"):ckText("Done");
      if(!placementId && confirmFocused)close.focus({preventScroll:true});
      if(placementId)placementLabel.textContent=ckText("Select a slot for “{0}”.", choice.label);
      slotField.replaceChildren(...model.slots.map((_,i)=>option(String(i+1),ckText("Slot ")+(i+1)+' / '+model.size)));
      slotField.value=String(editing);
      if(placementId)return;
      const catalog=model.catalog.map(action=>{
        const position=model.locations?.[action.id];
        const index=position?.index ?? model.slots.findIndex(entry=>entry.id===action.id)+1;
        const page=position?.page ?? model.page ?? 1;
        const from=page!==(model.page??1) ? (ckText("  ·  page ")+page+ckText(", slot ")+index)
          : index && index!==editing ? (ckText("  ·  from slot ")+index) : '';
        return option(action.id,action.label+from);
      });
      if(slot.id && !model.catalog.some(action=>action.id===slot.id)){
        const offline=option(slot.id,(slot.label||slot.id)+ckText("  ·  mod disabled"));offline.disabled=true;catalog.push(offline);
      }
      actionField.replaceChildren(option('',ckText("Empty")),...catalog);
      actionField.value=slot.id||'';
      const color=(slot.color||(slot.id && slot.fill)||getComputedStyle(root).getPropertyValue('--empty-slot').trim()).toUpperCase();
      if(document.activeElement!==hex)hex.value=color;
      choices.forEach((choice,k)=>choice.setAttribute('aria-pressed',String(color===palette[k][1])));
    }
    const slotAt=node=>{
      const mark=node?.closest('[data-cell],[data-label]');
      return mark && stage.contains(mark)?Number(mark.dataset.cell||mark.dataset.label):null;
    };
    const wheel=stage.querySelector('.ck-wheel');
    function originalLabelBounds() {
      const board=wheel.getBoundingClientRect();
      return Array.from(wheel.querySelectorAll('[data-label] text'),text=>{
        const box=text.getBoundingClientRect();
        return {slot:slotAt(text),left:(box.left-board.left)/board.width,right:(box.right-board.left)/board.width,
          top:(box.top-board.top)/board.height,bottom:(box.bottom-board.top)/board.height};
      });
    }
    function dropAt(x,y) {
      const node=document.elementFromPoint(x,y);
      if(!node || editor.contains(node) || !root.contains(node))return null;
      if(tray.contains(node))return 0;
      const slot=slotAt(node);
      if(slot!==null || !stage.contains(node))return slot;
      // Whitespace between lines of a wrapped label belongs to the same target.
      for(const text of stage.querySelectorAll('[data-label] text')){
        const r=text.getBoundingClientRect();
        if(x>=r.left && x<=r.right && y>=r.top && y<=r.bottom)return slotAt(text);
      }
      // A shorter replacement label must still accept a release at the same pointer.
      const board=wheel.getBoundingClientRect(), px=(x-board.left)/board.width, py=(y-board.top)/board.height;
      return drag?.labels?.find(r=>px>=r.left && px<=r.right && py>=r.top && py<=r.bottom)?.slot??null;
    }
    function refreshTrayPreview() {
      const current=window.ckSettingsDrag();
      for(const chip of trayList.querySelectorAll('[data-tray-action]')){
        chip.toggleAttribute('data-drag-source',!!current && current.from===0 && current.id===chip.dataset.trayAction);
      }
      const overTray=!!current && current.to===0;
      tray.toggleAttribute('data-drop-ready',!!current && current.from>0);
      tray.toggleAttribute('data-drop',overTray);
      incoming.hidden=!overTray;
      if(overTray)writeBadge(incoming,current.action);
    }
    function showDrag(x,y) {
      drag.x=x;drag.y=y;
      const target=dropAt(x,y);
      const to=target===null || target===drag.from?-1:target;
      if(to!==drag.to){
        drag.to=to;
        refreshTrayPreview();
        window.ckWheelDragChanged?.();
      }
      ghost.style.left=Math.max(0,Math.min(innerWidth-ghost.offsetWidth,x+13))+'px';
      ghost.style.top=Math.max(0,Math.min(innerHeight-ghost.offsetHeight,y+14))+'px';
    }
    function endDrag(cancelClick) {
      if(!drag)return;
      const id=drag.pointer, active=drag.active;
      drag=null;
      if(root.hasPointerCapture(id))root.releasePointerCapture(id);
      if(active) {
        root.classList.remove('ck-dragging');ghost.hidden=true;
        refreshTrayPreview();window.ckWheelDragChanged?.();
      }
      if(cancelClick)suppressClick=true;
    }
    function sourceStillPresent(gesture) {
      if(gesture.size!==model.size || gesture.revision!==model.revision)return false;
      if(gesture.from>0)return model.slots[gesture.from-1]?.id===gesture.id;
      const placed=model.locations ? model.locations[gesture.id] : model.slots.some(slot=>slot.id===gesture.id);
      return model.catalog.some(a=>a.id===gesture.id) && !placed;
    }
    function dragAction(gesture) {
      const action=model.catalog.find(a=>a.id===gesture.id);
      if(action)return action;
      const reserved=model.slots[gesture.from-1];
      return {...reserved,available:false,fill:'var(--empty-slot)',ink:'var(--empty-ink)',line:'var(--unavailable-line)'};
    }
    window.ckSettingsDrag=()=>drag?.active && sourceStillPresent(drag)?drag:null;
    root.addEventListener('pointerdown',event=>{
      if(!event.isPrimary || event.button!==0)return;
      suppressClick=false;
      if(drag || editing)return;
      const chip=event.target.closest('[data-tray-action]');
      // On touch, the grip initiates a drag and the rest of a tray chip allows scrolling.
      if(chip && event.pointerType==='touch' && !event.target.closest('.ck-grip'))return;
      const from=chip?0:slotAt(event.target);
      if(from===null)return;
      const entry=chip?model.catalog.find(a=>a.id===chip.dataset.trayAction):model.slots[from-1];
      if(!entry?.id)return;
      drag={pointer:event.pointerId,from,id:entry.id,size:model.size,revision:model.revision,
        x:event.clientX,y:event.clientY,active:false};
    });
    window.addEventListener('pointermove',event=>{
      if(!drag || drag.pointer!==event.pointerId)return;
      if(!(event.buttons&1)){endDrag(true);return;}
      if(!drag.active){
        if(Math.hypot(event.clientX-drag.x,event.clientY-drag.y)<6)return;
        // Model updates replace the SVG. Capture on the persistent root only after
        // the threshold, so clicking a segment still opens its normal editor.
        try {root.setPointerCapture(drag.pointer);} catch {endDrag(true);return;}
        drag.labels=originalLabelBounds();drag.action=dragAction(drag);
        drag.active=true;root.classList.add('ck-dragging');
        writeBadge(ghost,drag.action);ghost.hidden=false;
      }
      event.preventDefault();
      showDrag(event.clientX,event.clientY);
    },{passive:false});
    window.addEventListener('pointerup',event=>{
      if(!drag || drag.pointer!==event.pointerId)return;
      const gesture=drag;
      const target=gesture.active?dropAt(event.clientX,event.clientY):null;
      endDrag(gesture.active);
      if(target!==null && target!==gesture.from && sourceStillPresent(gesture)){
        send('transfer',[gesture.size,gesture.revision,gesture.from,target].join('/'),gesture.id);
      }
    });
    const cancelPointer=event=>{if(drag && drag.pointer===event.pointerId)endDrag(true);};
    window.addEventListener('pointercancel',cancelPointer);
    root.addEventListener('lostpointercapture',event=>{
      if(event.target===root)cancelPointer(event);
    });
    window.addEventListener('blur',()=>endDrag(true));
    document.addEventListener('visibilitychange',()=>{if(document.hidden)endDrag(true);});
    window.addEventListener('keydown',event=>{
      if(event.key==='Escape' && drag){
        event.preventDefault();event.stopImmediatePropagation();endDrag(true);
      }
    },true);
    root.addEventListener('click',event=>{
      // Do not turn the click synthesized after a drag into an editor or Back click.
      if(suppressClick && event.detail!==0){
        event.preventDefault();event.stopImmediatePropagation();suppressClick=false;
      }
    },true);
    root.querySelectorAll('[data-size]').forEach(b=>b.addEventListener('click',()=>{
      const n=Number(b.dataset.size);if(n===model.size)return;
      if(editing)closeEditor(false);
      send('size',String(n));
    }));
    stage.addEventListener('click',event=>{
      const mark=event.target.closest('[data-cell],[data-label]');
      if(mark && !editor.contains(mark))openEditor(Number(mark.dataset.cell||mark.dataset.label));
    });
    root.querySelector('.ck-center').addEventListener('click',()=>closeEditor(false));
    // A click on an empty area leaves the focus on the body, outside the root.
    document.addEventListener('keydown',event=>{
      if(event.key==='Escape'){
        event.preventDefault();event.stopPropagation();
        if(editing)closeEditor(true);else send('back');
      }
    });
    window.ckSettingsMessage=text=>{status.textContent=text||'';};
    window.ckSettingsEditing=()=>!editor.hidden;
    window.ckSettingsUpdate=next=>{
      const moved=next.activeSet!==model.activeSet || next.page!==model.page;
      const resized=next.size!==model.size;
      const setsChanged=JSON.stringify(next.sets)!==JSON.stringify(model.sets);
      const pagesChanged=next.pageCount!==model.pageCount;
      model=next;
      const sets=model.sets??[ckText("Default")];
      if(setsChanged || !setPicker.length)setPicker.replaceChildren(...sets.map((title,i)=>option(String(i+1),title)));
      setPicker.value=String(model.activeSet??1);
      if(moved || setsChanged || !setName.value && document.activeElement!==setName) {
        setName.value=sets[(model.activeSet??1)-1]??'';
      }
      newSet.disabled=sets.length>=12;
      if(pagesChanged || !pagePicker.length) {
        pagePicker.replaceChildren(...Array.from({length:model.pageCount??1},(_,i)=>option(String(i+1),ckText("Page ")+(i+1))));
      }
      pagePicker.value=String(model.page??1);
      newPage.disabled=(model.pageCount??1)>=32;
      syncPreferences();
      if(drag && (moved || !sourceStillPresent(drag)))endDrag(true);
      if(resized || moved){editing=0;placementId=null;editor.hidden=true;}
      fillTray();fillEditor();
      if(drag?.active){
        drag.action=dragAction(drag);writeBadge(ghost,drag.action);refreshTrayPreview();
      }
    };
    window.ckSettingsUpdate(initial);
  };
})();
