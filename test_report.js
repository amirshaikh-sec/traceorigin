const fs=require('fs'),assert=require('assert'),vm=require('vm');
const html=fs.readFileSync('sample/report.html','utf8'), raw=html.match(/id="data">([\s\S]*?)<\/script>/)[1];
const expect=JSON.parse(fs.readFileSync('sample/evidence.json','utf8'));assert.deepStrictEqual(JSON.parse(raw),expect);
class Element{children=[];appendChild(x){x.parentNode=this;this.children.push(x)} replaceChildren(){this.children=[]}click(){this.clicked=true}}
const e={},document={querySelector(s){return this.getElementById(s.slice(1))},getElementById(k){return e[k]??=new Element()},createElement(){return new Element()}};
document.getElementById('data').textContent=raw;
let blob;
vm.runInNewContext(html.split('<script>')[1].split('</script>')[0],{document,Blob,URL:{createObjectURL(b){blob=b}},setTimeout(){}});
assert.equal(e.report.children.length,10);e.filter.selectedIndex=1;e.filter.value='Regression';e.filter.onchange();assert.equal(e.report.children.length,3);
assert.equal(e.report.children[0].children[2].children[0].children.length,37);
e.download.onclick();blob.text().then(t=>{assert.deepStrictEqual(JSON.parse(t),expect);console.log('JS simulation OK')});
