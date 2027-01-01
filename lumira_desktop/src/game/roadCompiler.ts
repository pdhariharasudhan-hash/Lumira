import template from "./road.html?raw";

export function compileRoad(value: unknown) {
  const v = value as Record<string,unknown>;
  const choices:Record<string,string[]> = {
    world:["coast","city","forest"], weather:["rain","clear","snow"], time:["day","sunset","night"],
    car:["mint","blue","yellow","red"], difficulty:["easy","normal","hard"]
  };
  if (!v || Object.keys(v).length!==8 || Object.entries(choices).some(([k,items])=>
      typeof v[k]!=="string" || !items.includes(v[k] as string)) ||
      typeof v.traffic!=="boolean" || typeof v.distance!=="number" || !Number.isInteger(v.distance) ||
      v.distance<300 || v.distance>5000 || typeof v.seed!=="number" || !Number.isInteger(v.seed) ||
      v.seed<1 || v.seed>99999) throw new Error("This project contains an unsupported track.");
  const config=JSON.stringify(v).replace(/</g,"\\u003c");
  const html=template.replace(/\/\*TRACK\*\/.*?\/\*ENDTRACK\*\//,()=>config);
  if (html===template) throw new Error("Track template unavailable.");
  return html;
}
