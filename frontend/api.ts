export async function api(path:string, method="GET", data?:object) {
  const res = await fetch("/api/v1/"+path, {
    method, headers:{"Content-Type":"application/json","X-Forja":"studio"},
    body:JSON.stringify(data), signal:AbortSignal.timeout(path.includes("/suggest")?42000:20000)
  })
  const body = await res.json()
  if (res.status===401 && path==="workspace") return null
  if (!res.ok && !(path==="health" && res.status===503)) {
    throw new Error(body.detail || "Tente novamente.", {cause:res.status})
  }
  return body
}

