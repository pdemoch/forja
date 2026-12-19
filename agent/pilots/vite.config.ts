import { defineConfig } from "vite"
import react from "@vitejs/plugin-react"

export default defineConfig({
  plugins:[{
    name:"nexus-preview-labels",enforce:"pre",apply:"serve",
    transformIndexHtml(){
      return [{tag:"script",attrs:{type:"module",src:"/__forja/widget.js"},injectTo:"body"}]
    },
    transform(code,id){
      if(!id.endsWith("/src/App.tsx"))return
      return code.replace("AMBIENTE LOCAL","LABORATÓRIO").replace("Dados deste ambiente","Dados fictícios")
        .replace("Ambiente local","Dados fictícios")
    }
  },react()],
  cacheDir:".vite-lab",
  server:{
    host:"127.0.0.1",port:8030,strictPort:true,cors:false,preTransformRequests:false,
    watch:{usePolling:true,interval:450},
    proxy:{
      "/api":"http://127.0.0.1:8031",
      "/__forja":{target:"http://127.0.0.1:8031",changeOrigin:false}
    }
  }
})
