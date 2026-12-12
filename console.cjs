const {chromium}=require('playwright-core');
const {url,hash,user,password}=JSON.parse(require('node:fs').readFileSync(0,'utf-8'));
if (!/^https:$/.test(new URL(url).protocol)||!new URL(url).hostname.endsWith('.stackit.cloud')||!/^[a-f0-9]{64}$/.test(hash)) throw Error('bad endpoint');
(async()=>{
 const browser=await chromium.launch({channel:'chrome'});
 try {
  const page=await browser.newPage({viewport:{width:1280,height:960}});
  await page.goto(url,{waitUntil:'domcontentloaded'});
  await page.waitForTimeout(8000);
  const c=page.locator('canvas');
  await c.click();
  const press=async key=>page.keyboard.press(key);
  async function line(text){
   for(const ch of text){
    let key=/[a-z]/i.test(ch)?(ch===ch.toUpperCase()?'Shift+':'')+'Key'+ch.toUpperCase():/[0-9]/.test(ch)?'Digit'+ch:{'!':'Shift+Digit1','_':'Shift+Minus',' ':'Space','/':'Slash','-':'Minus','.':'Period','|':'Shift+Backslash','&':'Shift+Digit7'}[ch];
    if(!key)throw Error('key');
    await press(key);await page.waitForTimeout(45)
   }
   await press('Enter');await page.waitForTimeout(900)
  }
  await press('Control+c');await press('Enter'); await page.waitForTimeout(900);
  {
    await line(user);await line(password);await page.waitForTimeout(1700);await line('8');
  }
  await line('cd /usr/local/etc/lighttpd_webgui');
  const denseRows=async()=> c.evaluate(el=>{
    const a=el.getContext('2d').getImageData(0,0,el.width,el.height).data;
    const rows=[];
    for(let y=0;y<el.height;y++){
      let row=0;for(let x=0;x<el.width;x++)if(a[(y*el.width+x)*4]>120)row++;
      if(row>140)rows.push(row);
    } return rows
  });
  await line("clear");
  const before=await denseRows();
  if (before.length>30) throw Error('unclear console');
  // Compare a known reference pattern against the same pattern emitted
  // only when the locally observed TLS leaf matches the console certificate.
  const pattern='yes '+'W'.repeat(60)+' | head -20';
  await line(pattern);
  const reference=await denseRows();
  if(reference.length<100) throw Error('missing reference');
  await line('clear');
  if((await denseRows()).length>30) throw Error('console not cleared');
  await line('openssl x509 -in cert.pem -outform der | sha256 -q | grep -qx '+hash+' && '+pattern);
  await page.waitForTimeout(1700);
  const rows=await denseRows();
  await line('exit');
  if(JSON.stringify(reference.slice(-100))!==JSON.stringify(rows.slice(-100)))
    throw Error('certificate mismatch');
 }finally{await browser.close()}
})().catch(()=>{console.error('console check failed');process.exitCode=1});
