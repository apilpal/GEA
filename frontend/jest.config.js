module.exports = {
  testEnvironment: 'jsdom',

  extensionsToTreatAsEsm: ['.ts'],
  moduleFileExtensions: ['ts', 'tsx', 'js', 'jsx', 'json', 'node'],

  testMatch: [
    '**/__tests__/**/*.(test|spec).(ts|tsx|js)',
    '**/*.(test|spec).(ts|tsx|js)'
  ],

  setupFilesAfterEnv: ['<rootDir>/jest.setup.js'],

  collectCoverageFrom: [
    'src/**/*.{js,ts,tsx}',
    '!**/node_modules/**',
    '!**/coverage/**',
    '!**/*.d.ts',
    '!**/dist/**',
    '!**/build/**',
    '!src/js/**/*',
    '!**/test-setup.ts',
    '!src/test-utils.ts',
    '!src/mocks/**/*'
  ],

  coverageDirectory: '../frontend_coverage',
  coverageReporters: ['text', 'text-summary', 'html', 'lcov', 'json', 'json-summary'],

  maxWorkers: '50%',
  cache: true,
  clearMocks: true,

  transform: {
    '^.+\\.(ts|tsx)$': [
      'ts-jest',
      {
        useESM: true,
        tsconfig: '<rootDir>/tsconfig.jest.json'
      }
    ],
    '^.+\\.(js|jsx)$': [
      'ts-jest',
      {
        useESM: true,
        tsconfig: '<rootDir>/tsconfig.jest.json'
      }
    ]
  },

  moduleNameMapper: {
    '^(\\.{1,2}/.*)\\.js$': '$1',
    '^@/(.*)\\.js$': '<rootDir>/src/$1',
    '^@/(.*)$': '<rootDir>/src/$1'
  },

  transformIgnorePatterns: [
    'node_modules/(?!(.*\\.mjs$|@jest|jest-runtime|canvas))'
  ],

  testTimeout: 10000,

  reporters: [
    'default',
    [
      'jest-junit',
      {
        outputDirectory: '../test-results',
        outputName: 'jest-junit.xml',
        classNameTemplate: '{classname}-{title}',
        titleTemplate: '{classname}-{title}',
        ancestorSeparator: ' › ',
        usePathForSuiteName: true
      }
    ]
  ],

  detectOpenHandles: true,
  forceExit: true,

  testPathIgnorePatterns: [
    '/node_modules/',
    '/dist/',
    '/build/'
  ]
};
