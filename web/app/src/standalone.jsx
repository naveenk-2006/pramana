/* report.html: works offline, from a file, without a server. */
import { createRoot } from "react-dom/client";
import "./base.css";
import Floor2D from "./Floor2D.jsx";
import Report from "./Report.jsx";

const d = JSON.parse(document.getElementById("data").textContent);
createRoot(document.getElementById("page")).render(<Report r={d.result} trace={d.trace || []} Map={Floor2D} />);
