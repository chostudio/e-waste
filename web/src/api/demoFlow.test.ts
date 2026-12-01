/// <reference types="node" />
// The demo drive against a running API, driven by the client's own logic: poll while running, and at each
// pause post the recorded input the screen would offer. Skipped unless API_BASE is set, for example:
//   API_BASE=http://127.0.0.1:8080 npx vitest run src/api/demoFlow.test.ts
import { describe, expect, it } from "vitest";
import { parseGlbNodes } from "../test/fixtures";
import { arLink } from "../viewer/ar";
import { screenFor, shouldPoll } from "./polling";
import { nextRecordedInput } from "./recorded";
import type { StatusDocument } from "./status";

const base = process.env.API_BASE;

async function api(method: string, path: string, body?: unknown): Promise<{ status: number; doc: StatusDocument }> {
  const response = await fetch(`${base}${path}`, {
    method,
    headers: body === undefined ? {} : { "Content-Type": "application/json" },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  return { status: response.status, doc: (await response.json()) as StatusDocument };
}

describe.skipIf(!base)("demo drive against the API at API_BASE", () => {
  it("reaches ready through both pauses, and serves every file the manual needs", async () => {
    let { status, doc: job } = await api("POST", "/api/jobs/demo");
    expect(status).toBe(201);
    const screens: string[] = [];
    const posted: string[] = [];
    for (let round = 0; round < 100 && !["ready", "blocked", "failed"].includes(job.status); round++) {
      if (screens.at(-1) !== screenFor(job.status)) screens.push(screenFor(job.status));
      if (shouldPoll(job.status)) {
        await new Promise((resolve) => setTimeout(resolve, 200));
        job = (await api("GET", `/api/jobs/${job.id}`)).doc;
        continue;
      }
      const next = nextRecordedInput(job);
      expect(next, `nothing to post at ${job.status}`).not.toBeNull();
      const answer = await api("POST", `/api/jobs/${job.id}${next!.endpoint}`, next!.body);
      expect(answer.status, JSON.stringify(answer.doc)).toBe(200);
      posted.push(next!.endpoint);
      job = answer.doc;
    }
    screens.push(screenFor(job.status));

    expect(job.status, job.error).toBe("ready");
    expect(posted).toEqual(["/inventory", "/confirm", "/choose"]);
    expect(screens.filter((screen) => screen !== "progress")).toEqual(["confirm", "ideas", "manual"]);
    expect(job.stages).toHaveLength(9);
    // Which stages are stand-ins is the server's to say and changes as stages are built; done is what counts.
    expect(job.stages.every((stage) => stage.status === "done")).toBe(true);

    const manifest = job.artifacts.model_manifest!.payload;
    const graph = job.artifacts.step_graph!.payload;
    expect(manifest.steps).toHaveLength(16);
    expect(graph.steps.map((step) => step.id)).toEqual(manifest.steps.map((step) => step.id));
    const files = job.files!;
    const types: Record<string, string> = {
      [manifest.glb_key]: "model/gltf-binary",
      [manifest.exploded_glb_key!]: "model/gltf-binary",
      [manifest.usdz_key!]: "model/vnd.usdz+zip",
      [manifest.thumbnail_key!]: "image/png",
    };
    for (const [key, type] of Object.entries(types)) {
      const response = await fetch(new URL(files[key]!, base));
      expect(response.status, key).toBe(200);
      expect(response.headers.get("content-type"), key).toBe(type);
      if (key === manifest.glb_key) {
        const nodes = parseGlbNodes(Buffer.from(await response.arrayBuffer()));
        for (const part of manifest.parts) expect(nodes.has(part.node_name), part.id).toBe(true);
      } else {
        await response.arrayBuffer();
      }
    }
    const ios = arLink("ios", manifest, files, `${base}/`, "Exploded model");
    expect(ios?.kind === "ios" && (await fetch(ios.href)).headers.get("content-type")).toBe("model/vnd.usdz+zip");

    expect((await fetch(`${base}/api/jobs/${job.id}`, { method: "DELETE" })).status).toBe(204);
  }, 60_000);
});
