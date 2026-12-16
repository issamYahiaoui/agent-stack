// Lint for the Cloudflare Worker and its tests (`make lint` runs it on worker/ and tests/worker/).
// The Python code is linted by ruff.
import eslint from "@eslint/js";
import tseslint from "typescript-eslint";

export default tseslint.config(
  {
    files: ["worker/**/*.ts", "tests/worker/**/*.ts"],
    extends: [eslint.configs.recommended, tseslint.configs.strictTypeChecked],
    languageOptions: {
      parserOptions: { projectService: true, tsconfigRootDir: import.meta.dirname },
    },
  },
  {
    // node:test's describe() and it() return promises the runner itself awaits.
    files: ["tests/worker/**/*.ts"],
    rules: { "@typescript-eslint/no-floating-promises": "off" },
  },
);
