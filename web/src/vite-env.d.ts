/// <reference types="vite/client" />

interface ImportMetaEnv {
  /** "1" or "true": the start screen offers "Film your own device". Off by default (src/screens/start.ts). */
  readonly VITE_LIVE_UPLOADS?: string;
}

interface ImportMeta {
  readonly env: ImportMetaEnv;
}
