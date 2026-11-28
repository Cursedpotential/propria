Sources form discoverability coordination — 2026-11-05

Parent observed existing QA2 at 1672x941: New container name has no visible input boundary while Target container does. Design owner is adjusting scoped input borders. This lane preserves shared stylesheet ownership and makes no competing presentation patch.

Source diagnosis: assembly-pane.tsx wraps New container name in a label and renders a bare input without a type attribute. studio.css .studio-assembly input/select supplies width/min-width only; its assembly fieldset border reset is not an input boundary. Current workspace.css does not yet supply a Sources-specific text-field boundary. A CSS selector restricted to input[type="text"] would miss the bare input; scoped text-like inputs must include absent type and exclude checkbox/radio controls. Setting border-color alone cannot restore a zero-width border.

Design-owner acceptance checklist:
- Empty/unfocused New container name is visibly a writable control, using approved control border, surface, radius and padding.
- Keyboard focus is clear, not clipped by the right pane; label remains associated and visible.
- Disabled/review-locked fields remain readable and visibly unavailable.
- Apply consistent treatment to package-group and planned-relative-destination inputs and accepted-member search; avoid changing native checkbox dimensions/behavior.
- Folders, Archives and Files remain independent checkboxes. Back to all cards remains discoverable.
- Inspect at 1672x941 and narrower desktop widths; distinguish this visual proof from a full browse/selection/Stage/Accept workflow.

No application/test edit, upload, deployment, membership write or file move occurred for this check. Full browsing/membership proof still depends on actual backend availability and browser verification. Existing QA2 exact a87 hook identity remains verified, but new focused audit helper transfers are still awaiting explicit authorization.
