import React,{useEffect,useState} from "react"
import {createRoot} from "react-dom/client"
import "@fontsource-variable/manrope/index.css"
import "./interaction.css"
import "./app.css"
import {api} from "./api"
import {Surface,type Layout,type Data} from "./Surface"

type App={name:string,layout:Layout,records:Data}
function Local(){
  const [app,setApp]=useState<App>()
  const [failed,setFailed]=useState(false)
  function open(){
    setFailed(false)
    api("apps/local").then((a:App)=>{document.title=a.name;setApp(a)}).catch(()=>setFailed(true))
  }
  useEffect(open,[])
  return <main>
    {app?<Surface standalone owner name={app.name} layout={app.layout} initial={app.records} appId="local"/>:
      failed?<><h1>Aplicativo indisponível</h1><p role="alert">Não foi possível abrir os dados. Confira a conexão com o banco.</p>
        <button onClick={open}>Tentar novamente</button></>:<h1>Abrindo aplicativo…</h1>}
  </main>
}
createRoot(document.getElementById("root")!).render(<Local/>)
