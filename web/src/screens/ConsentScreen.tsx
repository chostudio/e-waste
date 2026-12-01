// Shown before every recording (web-client requirement 1). What it promises is what the backend does:
// housekeeping deletes the raw video 24 hours after upload, and DELETE removes the job with all its files.
import { ScreenHeader } from "./common";

export function ConsentScreen({ onAgree, onBack }: { onAgree: () => void; onBack: () => void }) {
  return (
    <main className="page">
      <ScreenHeader eyebrow="Your own device" title="Before you film" />
      <section className="card">
        <ul className="consent">
          <li>
            <strong>Frames go to a third-party AI.</strong> Still frames and close-ups of the label from your video
            are sent to an outside AI service, which identifies the device.
          </li>
          <li>
            <strong>The raw video is deleted after 24 hours.</strong> The frames and the job stay until you delete
            the job. Every screen of your job has a button that deletes it with one tap.
          </li>
          <li>
            <strong>Film only the device.</strong> Keep faces, mail and screens out of the shot.
          </li>
        </ul>
      </section>
      <div className="actions">
        <button className="primary big" onClick={onAgree}>
          I agree, film my device
        </button>
        <button onClick={onBack}>Back</button>
      </div>
    </main>
  );
}
