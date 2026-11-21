import { defineConfig } from "vitest/config";

// The tested modules need no browser: the pose model, coordinates, clips, polling, recorded inputs, idea groups,
// the upload flow and its limits, and which screens offer deletion.
export default defineConfig({
  test: {
    environment: "node",
    include: ["src/**/*.test.ts"],
  },
});
