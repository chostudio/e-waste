// One PUT of the file to the presigned URL. XMLHttpRequest, because fetch reports no upload progress.
import { PutError } from "./flow";

export function putFile(
  url: string,
  file: Blob,
  onProgress: (loaded: number, total: number) => void,
  signal: AbortSignal,
): Promise<void> {
  return new Promise((resolve, reject) => {
    if (signal.aborted) {
      reject(new DOMException("The upload was cancelled.", "AbortError"));
      return;
    }
    const xhr = new XMLHttpRequest();
    const abort = () => xhr.abort();
    const done = () => signal.removeEventListener("abort", abort);
    xhr.open("PUT", url);
    // Only the host header is signed, so the browser's own Content-Type (the file's type) is fine.
    xhr.upload.onprogress = (event) => onProgress(event.loaded, event.lengthComputable ? event.total : file.size);
    xhr.onload = () => {
      done();
      if (xhr.status >= 200 && xhr.status < 300) resolve();
      else reject(new PutError(xhr.status));
    };
    xhr.onerror = () => {
      done();
      reject(new PutError(0));
    };
    xhr.onabort = () => {
      done();
      reject(new DOMException("The upload was cancelled.", "AbortError"));
    };
    signal.addEventListener("abort", abort, { once: true });
    xhr.send(file);
  });
}
