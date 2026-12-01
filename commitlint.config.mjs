// Conventional commits. subject-case is off because it rejects subjects that open with an
// acronym (README, ADR, MCP); type, scope and format rules stay enforced.
export default {
  extends: ["@commitlint/config-conventional"],
  rules: { "subject-case": [0] },
};
