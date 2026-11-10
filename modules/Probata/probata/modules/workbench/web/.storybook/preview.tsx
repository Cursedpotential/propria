// Byline: Codex · GPT-5.6-Sol · 2026-08-30
import type { Preview } from "@storybook/react-vite";
import type { Decorator } from "@storybook/react";
import "../src/app/globals.css";

// Byline: Claude Code · Opus 5.5 · 2026-11-10 (light/dark toolbar removed; stories render on the approved workspace tokens)
const withPlatformCanvas: Decorator = (Story) => {
  document.documentElement.classList.add("propria-workspace-v1");
  return (
    <div className="min-h-screen bg-pw-canvas text-pw-text-primary">
      <Story />
    </div>
  );
};

const preview: Preview = {
  decorators: [withPlatformCanvas],
  parameters: {
    a11y: {
      test: "error",
    },
    backgrounds: {
      disable: true,
    },
    controls: {
      matchers: {
        color: /(background|color)$/i,
        date: /Date$/i,
      },
    },
    layout: "fullscreen",
  },
};

export default preview;
