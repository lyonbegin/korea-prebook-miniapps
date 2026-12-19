import {cpSync,existsSync,mkdirSync,rmSync} from "node:fs";
import {resolve} from "node:path";
const source=resolve("unni-global-clone/frontend/dist");
const destination=resolve("dist");
if(!existsSync(resolve(source,"index.html")))throw new Error("HITEL frontend build output is missing");
rmSync(destination,{recursive:true,force:true});
mkdirSync(destination,{recursive:true});
cpSync(source,destination,{recursive:true});
console.log("HITEL preview dist is ready");
