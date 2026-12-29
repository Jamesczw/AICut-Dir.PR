const path=require('path'),fs=require('fs'),req=require('module').createRequire(path.resolve('package.json'))
async function run(){
 const {bundle}=req('@remotion/bundler'),{selectComposition,renderMedia}=req('@remotion/renderer')
 const serveUrl=await bundle({entryPoint:path.resolve('index.jsx'),publicDir:path.resolve('public'),enableCaching:false,outDir:process.argv[2]})
 const out=process.cwd()
 process.chdir(process.argv[3])
 const composition=await selectComposition({serveUrl,id:'Film'})
 const alpha=JSON.parse(fs.readFileSync(path.join(out,'params.json'),'utf8').replace(/^\uFEFF/, '')).透明通道===true
 const format=alpha?{codec:'prores',proResProfile:'4444',pixelFormat:'yuva444p10le',imageFormat:'png'}:{codec:'h264'}
 await renderMedia({composition,serveUrl,outputLocation:path.join(out,alpha?'movie.mov':'movie.mp4'),...format,concurrency:2})
 fs.writeFileSync(path.join(out,'frames.json'),JSON.stringify({frames:composition.durationInFrames,fps:composition.fps}))
}
run().catch(e=>{console.error(e);process.exitCode=1})
