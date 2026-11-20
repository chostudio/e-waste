import { defineConfig } from "vitest/config";

// The tested modules need no browser: the pose model, coordinates, clips, polling, recorded inputs, idea groups.
export default defineConfig({
  test: {
    environment: "node",
    include: ["src/**/*.test.ts"],
  },
});
