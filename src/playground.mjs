// Original offline browser adapter. No remote requests or user accounts.
import {compileTheme,contrastRatio,TokenError} from "./tokens.mjs";
import {compareThemes} from "./compare.mjs";
const $=selector=>document.querySelector(selector);
const initial=Object.freeze({brand:"#2563eb",text:"#111827",surface:"#ffffff",spacing:16});
const startingTheme={
 color:{brand:initial.brand,text:initial.text,surface:initial.surface,action:"{color.brand}"},
 spacing:{base:initial.spacing+"px"}
};
let latestCss="";
function readTheme(){
 const brand=$("#brand-hex").value;
 if(!/^#[0-9a-fA-F]{6}$/.test(brand))
  throw new TokenError("Brand hex must use #RRGGBB.");
 const spacing=Number($("#spacing").value);
 if(!Number.isSafeInteger(spacing)||spacing<4||spacing>32||spacing%4!==0)
  throw new TokenError("Spacing must be 4–32 in increments of 4.");
 return {
  color:{brand,text:$("#text-color").value,
         surface:$("#surface").value,action:"{color.brand}"},
  spacing:{base:spacing+"px"}
 };
}
function render(){
 $("#theme-changes").replaceChildren();
 $("#comparison-status").textContent="Comparison unavailable until the current inputs are valid.";
 try{
  const theme=readTheme();
  $("#brand-hex").setAttribute("aria-invalid","false");
  $("#brand").value=theme.color.brand;
  const {resolved,css}=compileTheme(theme);
  const comparison=compareThemes(startingTheme,theme);
  for(const change of comparison.changes){
   const item=document.createElement("li");
   item.textContent=change.token+": "+change.before+" → "+change.after;
   $("#theme-changes").append(item);
  }
  $("#comparison-status").textContent=comparison.summary.changed+" of "+
   Object.keys(resolved).length+" resolved tokens changed from the starting theme.";
  const colors={brand:resolved["color.brand"],text:resolved["color.text"],
   surface:resolved["color.surface"],action:resolved["color.action"]};
  for(const [key,value] of Object.entries(colors))
   $("#preview").style.setProperty("--color-"+key,value);
  $("#preview").style.setProperty("--spacing-base",resolved["spacing.base"]);
  $("#preview").style.padding=resolved["spacing.base"];
  $("#spacing-output").textContent=String(Number($("#spacing").value));
  $("#compiled").value=css;
  latestCss=css;
  const ratio=contrastRatio(colors.text,colors.surface);
  $("#metric").textContent="Text / surface contrast: "+ratio.toFixed(2)+":1 (numerical example only)";
  $("#status").textContent="Compiled locally; no file uploaded.";
  $("#download").disabled=false;
 }catch(error){
  $("#brand-hex").setAttribute("aria-invalid",String(!/^#[0-9a-fA-F]{6}$/.test($("#brand-hex").value)));
  $("#status").textContent=error instanceof TokenError?"Invalid fictional token input. Use a six-digit brand hex color and valid spacing.":"Unable to compile sample.";
  $("#download").disabled=true;
 }
}
["#brand","#brand-hex","#text-color","#surface","#spacing"].forEach(id=>{
 const update=()=>{
  if(id==="#brand")$("#brand-hex").value=$("#brand").value;
  render();
 };
 $(id).addEventListener("input",update);
 $(id).addEventListener("change",update);
});
$("#reset").addEventListener("click",()=>{
 $("#brand-hex").value=initial.brand;
 $("#brand").value=initial.brand;$("#text-color").value=initial.text;
 $("#surface").value=initial.surface;$("#spacing").value=String(initial.spacing);
 render();$("#brand").focus();
});
$("#download").addEventListener("click",()=>{
 if(!latestCss||$("#download").disabled)return;
 const anchor=document.createElement("a");
 anchor.href="data:text/css;charset=utf-8,"+encodeURIComponent(latestCss);
 anchor.download="fictional-theme-tokens.css";
 document.body.append(anchor);anchor.click();anchor.remove();
 $("#status").textContent="Compiled fictional CSS prepared for local download; nothing uploaded.";
});
render();

