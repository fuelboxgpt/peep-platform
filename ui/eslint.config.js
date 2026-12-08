import js from "@eslint/js";
import reactHooks from "eslint-plugin-react-hooks";
import globals from "globals";
import tseslint from "typescript-eslint";

export default tseslint.config(
  { ignores: ["dist", "node_modules", "playwright-report", "test-results"] },
  {
    files: ["**/*.{ts,tsx}"],
    extends: [js.configs.recommended, ...tseslint.configs.recommended],
    languageOptions: { globals: { ...globals.browser, ...globals.node } },
    plugins: { "react-hooks": reactHooks },
    rules: {
      ...reactHooks.configs.recommended.rules,
      // values from the API are shown as text only: no raw HTML anywhere (PR-UI01A-004; probe test src/lint.test.ts)
      "no-restricted-syntax": ["error",
        { selector: "MemberExpression[property.name=/^(innerHTML|outerHTML|insertAdjacentHTML)$/]", message: "Show API values as text only (no raw HTML)." },
        { selector: "MemberExpression[computed=true][property.value=/^(innerHTML|outerHTML|insertAdjacentHTML)$/]", message: "Show API values as text only (no raw HTML)." },
        { selector: "CallExpression[callee.property.name='writeln'][callee.object.name='document']", message: "No document.writeln." },
        { selector: "JSXAttribute[name.name='dangerouslySetInnerHTML']", message: "Show API values as text only (no raw HTML)." },
        { selector: "CallExpression[callee.property.name='write'][callee.object.name='document']", message: "No document.write." }],
    },
  },
);
