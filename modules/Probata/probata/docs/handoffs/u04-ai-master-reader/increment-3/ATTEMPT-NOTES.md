# Donor verification attempts

The first run passed lint, TypeScript/Vite, 228 smoke tests and Storybook. The retry viewer rendered the expected legitimate JSON text, confirmed in its captured page text, but a generic pre selector matched Storybook’s hidden error container. The final test scopes to the actual viewer. Final runtime composition also wires the viewer into AiMasterReader.readAssetBytes, so all required gates rerun after that change. Failed outputs are retained under attempt-1.
