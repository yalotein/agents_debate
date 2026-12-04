import pluginVue from 'eslint-plugin-vue'
import tseslint from 'typescript-eslint'

// One door to the server (design 20 section 7, B8): no network call outside src/api/.
const network = ['fetch', 'EventSource', 'XMLHttpRequest'].map((name) => ({
  name,
  message: 'Call the server only through src/api/ (design 20 section 7).',
}))

export default tseslint.config(
  { ignores: ['dist/', 'node_modules/', 'src/api/schema.d.ts'] },
  ...tseslint.configs.recommended,
  ...pluginVue.configs['flat/recommended'],
  {
    files: ['**/*.vue'],
    languageOptions: { parserOptions: { parser: tseslint.parser } },
  },
  {
    files: ['src/**/*.{ts,vue}'],
    rules: {
      'no-restricted-globals': ['error', ...network],
      'no-restricted-properties': [
        'error',
        ...network.map(({ name, message }) => ({ object: 'window', property: name, message })),
      ],
      // Untrusted text reaches the page only through src/render/SafeText (design 12 section 5), which builds
      // Vue nodes, never HTML.
      'vue/no-v-html': 'error',
      'vue/multi-word-component-names': 'off',
      'vue/max-attributes-per-line': 'off',
      'vue/singleline-html-element-content-newline': 'off',
      'vue/html-self-closing': 'off',
    },
  },
  {
    files: ['src/api/**/*.ts'],
    rules: { 'no-restricted-globals': 'off', 'no-restricted-properties': 'off' },
  },
)
