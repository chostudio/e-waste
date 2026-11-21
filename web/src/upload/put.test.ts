import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { PutError } from "./flow";
import { putFile } from "./put";

// A stand-in for the browser's XMLHttpRequest that records what putFile does with it.
class FakeXhr {
  static last: FakeXhr | null = null;
  method = "";
  url = "";
  sent: Blob | null = null;
  status = 0;
  abort = vi.fn(() => this.onabort?.());
  upload: { onprogress: ((event: { loaded: number; total: number; lengthComputable: boolean }) => void) | null } = {
    onprogress: null,
  };
  onload: (() => void) | null = null;
  onerror: (() => void) | null = null;
  onabort: (() => void) | null = null;
  constructor() {
    FakeXhr.last = this;
  }
  open(method: string, url: string) {
    this.method = method;
    this.url = url;
  }
  send(body: Blob) {
    this.sent = body;
  }
  finish(status: number) {
    this.status = status;
    this.onload?.();
  }
}

const file = new Blob([new Uint8Array(100)], { type: "video/mp4" });
const xhr = () => FakeXhr.last!;

beforeEach(() => {
  FakeXhr.last = null;
  vi.stubGlobal("XMLHttpRequest", FakeXhr);
});
afterEach(() => vi.unstubAllGlobals());

describe("putFile", () => {
  it("PUTs the file to the URL and resolves on a 2xx", async () => {
    const promise = putFile("https://s3.test/video?sig", file, () => undefined, new AbortController().signal);
    expect(xhr().method).toBe("PUT");
    expect(xhr().url).toBe("https://s3.test/video?sig");
    expect(xhr().sent).toBe(file);
    xhr().finish(200);
    await expect(promise).resolves.toBeUndefined();
  });

  it("rejects with the status when the storage answers outside 2xx", async () => {
    const promise = putFile("https://s3.test/video", file, () => undefined, new AbortController().signal);
    xhr().finish(403);
    await expect(promise).rejects.toMatchObject({ name: "Error", status: 403 });
    await expect(promise).rejects.toBeInstanceOf(PutError);
  });

  it("rejects with status 0 on a network error", async () => {
    const promise = putFile("https://s3.test/video", file, () => undefined, new AbortController().signal);
    xhr().onerror?.();
    await expect(promise).rejects.toMatchObject({ status: 0 });
  });

  it("reports progress, falling back to the file size when the total is unknown", async () => {
    const seen: [number, number][] = [];
    const promise = putFile("https://s3.test/video", file, (loaded, total) => seen.push([loaded, total]), new AbortController().signal);
    xhr().upload.onprogress?.({ loaded: 40, total: 100, lengthComputable: true });
    xhr().upload.onprogress?.({ loaded: 70, total: 0, lengthComputable: false });
    xhr().finish(200);
    await promise;
    expect(seen).toEqual([
      [40, 100],
      [70, 100],
    ]);
  });

  it("calls xhr.abort() when the signal is aborted, and rejects with AbortError", async () => {
    const controller = new AbortController();
    const promise = putFile("https://s3.test/video", file, () => undefined, controller.signal);
    expect(xhr().abort).not.toHaveBeenCalled();
    controller.abort();
    expect(xhr().abort).toHaveBeenCalledTimes(1);
    await expect(promise).rejects.toMatchObject({ name: "AbortError" });
  });

  it("does not start a request when the signal is already aborted", async () => {
    const controller = new AbortController();
    controller.abort();
    await expect(putFile("https://s3.test/video", file, () => undefined, controller.signal)).rejects.toMatchObject({
      name: "AbortError",
    });
    expect(FakeXhr.last).toBeNull();
  });

  it("stops listening to the signal once the request has ended", async () => {
    const controller = new AbortController();
    const promise = putFile("https://s3.test/video", file, () => undefined, controller.signal);
    xhr().finish(200);
    await promise;
    controller.abort();
    expect(xhr().abort).not.toHaveBeenCalled();
  });
});
