'use strict';
const program=document.getElementById('os-program');
const toggle=document.getElementById('os-expand');
if(program&&toggle){
 toggle.addEventListener('click',()=>{
  const items=[...program.querySelectorAll('details')];
  const open=items.some(item=>!item.open);
  items.forEach(item=>{item.open=open;});
  toggle.textContent=open?'Свернуть программу':'Раскрыть всю программу';
  toggle.setAttribute('aria-expanded',String(open));
 });
}
