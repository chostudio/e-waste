import { Component, type ReactNode } from "react";

/**
 * Catches a render error below it, such as a lazy chunk that failed to load, and shows a short message with a
 * reload button instead of a blank page. A job stored in this tab is reopened by the reload.
 */
export class ErrorBoundary extends Component<{ children: ReactNode }, { failed: boolean }> {
  override state = { failed: false };

  static getDerivedStateFromError() {
    return { failed: true };
  }

  override render() {
    if (!this.state.failed) return this.props.children;
    return (
      <main className="page">
        <h1>Something went wrong</h1>
        <p className="lead">This part of the app could not load. Check your connection, then reload the page.</p>
        <button className="primary big" onClick={() => window.location.reload()}>
          Reload the page
        </button>
      </main>
    );
  }
}
