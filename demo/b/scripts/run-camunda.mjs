import { spawn } from "node:child_process";
import { win32 as path } from "node:path";

// The PowerShell wrapper supplies NTFS short paths. Node passes the working
// directory literally; PowerShell otherwise expands it back to a spaced path.
const [binary, action, configDirectory] = process.argv.slice(2);
if (process.platform !== "win32" || !binary || !["start", "stop"].includes(action)) {
  throw new Error("Use scripts/camunda-local.ps1 for the local Windows runtime.");
}
const directory = path.dirname(binary);
if (directory.includes(" ")) throw new Error("The runtime launch directory must be space-free.");
const args = action === "start"
  ? ["start", "--no-browser", "--port", "8080", "--config",
      path.relative(directory, path.join(configDirectory, "camunda-local.yaml"))]
  : ["stop"];
const child = spawn(binary, args, { cwd: directory, stdio: "inherit", windowsHide: true });
child.on("error", error => { console.error(error.message); process.exitCode = 1; });
child.on("exit", code => { process.exitCode = code ?? 1; });
