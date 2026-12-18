import {chromium} from 'playwright'
const browser=await chromium.launch()
try{
 const page=await browser.newPage({viewport:{width:1400,height:950}})
 page.on('pageerror',console.log)
 page.on('console',msg=>console.log(msg.text()))
 await page.goto('http://127.0.0.1:8147/',{waitUntil:'networkidle'})
 console.log((await page.locator('body').innerText()).slice(0,350))
 await page.screenshot({path:'../../desktop.png'})
 await page.setViewportSize({width:390,height:844})
 await page.screenshot({path:'../../mobile.png'})
 await page.pdf({path:'../../print.pdf',format:'A4'})
}finally{await browser.close()}
