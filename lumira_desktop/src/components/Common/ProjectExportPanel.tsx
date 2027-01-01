import {useRef,useState} from "react";
import {api,type JsonObject} from "../../api/client";
export function ProjectExportPanel(props:{project:string;version:string}) {
  return <ProjectExportScope key={JSON.stringify([props.project,props.version])} {...props}/>;
}
function ProjectExportScope({project,version}:{project:string;version:string}) {
  const [result,setResult]=useState<JsonObject|null>(null),[error,setError]=useState(""),[busy,setBusy]=useState(false);
  const pending=useRef(false);
  async function create() {
    if(pending.current||!project||!version)return;
    pending.current=true;setBusy(true);setResult(null);setError("");
    try {
      const response=await api.projectTextExport(project,version);
      const artifact=response.artifact as JsonObject|undefined;
      if(response.success!==true||response.project!==project||response.version!==version||!artifact||typeof artifact.artifact_id!=="string"||!Array.isArray(response.files)||response.files.some(file=>typeof file!=="string")||response.file_count!==response.files.length||response.source_modified!==false)throw new Error("Export could not be confirmed.");
      setResult(response);
    }catch(failure){setError(failure instanceof Error?failure.message:"Project export failed.");}
    finally{pending.current=false;setBusy(false);}
  }
  const artifact=result?.artifact as JsonObject|undefined;
  return <section className="goal-decomposition">
    <h3>Export selected project text</h3><p>{project} / {version}. Copies eligible top-level text files into a ZIP. Known credential filenames and recognized secret assignments are excluded; review before sharing. Source files are not modified or executed.</p>
    <button type="button" disabled={busy||!project||!version} onClick={()=>void create()}>Create project text ZIP</button>
    {error&&<p role="alert">{error}</p>}
    {result&&artifact&&typeof artifact.artifact_id==="string"&&<><p role="status">{String(result.file_count)} files copied into a local artifact.</p><p>{(result.files as string[]).join(", ")}</p><a download={project+"-"+version+".zip"} href={api.artifactContentUrl(artifact.artifact_id)}>Download project text ZIP</a></>}
  </section>;
}
