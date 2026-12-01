// Record or pick a clip (web-client requirement 2). The length is checked here, before anything is sent; the
// size needs the job's max_bytes, so the upload checks it.
import { type ChangeEvent, useState } from "react";
import { readDuration } from "../upload/duration";
import { clipRefusal } from "../upload/limits";
import { ScreenHeader } from "./common";

function FileButton({
  label,
  capture,
  primary,
  disabled,
  onFile,
}: {
  label: string;
  capture: boolean;
  primary?: boolean;
  disabled: boolean;
  onFile: (file: File) => void;
}) {
  const onChange = (event: ChangeEvent<HTMLInputElement>) => {
    const file = event.target.files?.[0];
    event.target.value = ""; // so that picking the same clip again still counts
    if (file) onFile(file);
  };
  return (
    <label className={`file-button ${primary ? "primary" : ""}`} aria-disabled={disabled}>
      {label}
      <input
        type="file"
        accept="video/*"
        capture={capture ? "environment" : undefined}
        disabled={disabled}
        onChange={onChange}
      />
    </label>
  );
}

export function CaptureScreen({ onPicked, onBack }: { onPicked: (file: File) => void; onBack: () => void }) {
  const [checking, setChecking] = useState(false);
  const [refusal, setRefusal] = useState<string | null>(null);

  const check = async (file: File) => {
    setRefusal(null);
    setChecking(true);
    const seconds = await readDuration(file);
    setChecking(false);
    const problem = clipRefusal(file.type, seconds);
    if (problem) setRefusal(problem);
    else onPicked(file);
  };

  return (
    <main className="page">
      <ScreenHeader eyebrow="Your own device" title="Film your device" />
      <section className="card">
        <ul className="plain-list">
          <li>Film for 10 to 30 seconds.</li>
          <li>Turn the device slowly so that every side and its label show.</li>
          <li>Film only the device: no faces, mail or screens.</li>
        </ul>
      </section>
      <div className="actions">
        <FileButton label="Record a video" capture primary disabled={checking} onFile={(file) => void check(file)} />
        <FileButton label="Choose a saved video" capture={false} disabled={checking} onFile={(file) => void check(file)} />
        {checking && (
          <p className="lead" aria-live="polite">
            Checking the clip...
          </p>
        )}
        {refusal && (
          <p className="problem" role="alert">
            {refusal}
          </p>
        )}
        <button onClick={onBack} disabled={checking}>
          Back
        </button>
      </div>
    </main>
  );
}
