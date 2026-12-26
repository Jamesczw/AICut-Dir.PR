const path=require('path'),fs=require('fs'),req=require('module').createRequire(path.resolve('package.json'))
async function run(){
 const {bundle}=req('@remotion/bundler'),{selectComposition,renderMedia}=req('@remotion/renderer')
 const serveUrl=await bundle({entryPoint:path.resolve('index.jsx'),publicDir:path.resolve('public'),enableCaching:false,outDir:process.argv[2]})
 const out=process.cwd()
 process.chdir(process.argv[3])
 const composition=await selectComposition({serveUrl,id:'Film'})
 await renderMedia({composition,serveUrl,outputLocation:path.join(out,'movie.mp4'),codec:'h264',concurrency:2})
 fs.writeFileSync(path.join(out,'frames.json'),JSON.stringify({frames:composition.durationInFrames,fps:composition.fps}))
}
run().catch(e=>{console.error(e);process.exitCode=1})
