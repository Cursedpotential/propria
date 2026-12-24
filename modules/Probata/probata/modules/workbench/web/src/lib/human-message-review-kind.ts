/** Native reviews reopen exact normalized message turns instead of AI-export citations. */
export function isNativeMessageReview<T extends object>(candidate: T): candidate is Extract<T, { turns: unknown }> {
  return "turns" in candidate;
}
