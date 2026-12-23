import { lazy, Suspense, useState } from "react";
import Floor2D from "./Floor2D.jsx";

const Floor3D = lazy(() => import("./Floor3D.jsx"));
export function Floor(props) {
  const [flat, setFlat] = useState(false);
  return flat ? <Floor2D {...props} /> : <Suspense fallback={<div className={props.className} />}><Floor3D {...props} onFail={() => setFlat(true)} /></Suspense>;
}
