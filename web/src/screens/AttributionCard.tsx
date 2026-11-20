// Credits (web-client requirement 11; teardown requirement 8): iFixit and the guide authors, every source the
// teardown and the product check used, and the 3D asset credits from the manifest.
import type { ModelManifest, SourceRef } from "../api/contracts";
import { safeUrl } from "../api/sources";
import { Card, SourceList } from "./common";

export function AttributionCard({
  manifest,
  teardownSources,
  productSources,
}: {
  manifest: ModelManifest;
  teardownSources: readonly SourceRef[];
  productSources: readonly SourceRef[];
}) {
  const guides = teardownSources.filter((source) => source.kind === "ifixit_guide");
  const authors = [...new Set(guides.flatMap((guide) => guide.authors ?? []))];
  const licenses = [...new Set(guides.map((guide) => guide.license).filter(Boolean))];
  return (
    <Card title="Credits and sources" className="attribution">
      {guides.length > 0 && (
        <p>
          Teardown facts come from iFixit guides
          {authors.length > 0 && <> by {authors.join(", ")}</>}
          {licenses.length > 0 && <>, licensed {licenses.join(", ")}</>}. The steps here are in our own words and link
          to the guides; iFixit's own warnings are in the guides themselves.
        </p>
      )}
      <h4>How it comes apart</h4>
      <SourceList sources={teardownSources} />
      <h4>What the device is</h4>
      <SourceList sources={productSources} />
      <h4>3D assets</h4>
      {manifest.attribution.length === 0 ? (
        <p className="fine">The model's manifest lists no third-party 3D assets.</p>
      ) : (
        <ul className="sources">
          {manifest.attribution.map((item) => (
            <li key={item.asset}>
              {safeUrl(item.url) ? (
                <a href={safeUrl(item.url)!} target="_blank" rel="noopener noreferrer">
                  {item.asset}
                </a>
              ) : (
                item.asset
              )}
              <span className="fine">
                {" "}
                ({[item.author ? `by ${item.author}` : null, item.license].filter(Boolean).join(", ")})
              </span>
            </li>
          ))}
        </ul>
      )}
    </Card>
  );
}
