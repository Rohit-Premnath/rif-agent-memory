# Pre-specified checks (PREREG §9)

1. Chroma store after test equals study + distractor (+ restudy) documents exactly: PASS (20 runs)
2. Targets unique across personas: PASS; in distractors: PASS; in any practice question: PASS
3a. Every run has 36 practice trials, 8 test queries (+8 delayed on decay ON), write-back on every retrieval trial (except Chroma): PASS
3b. Platform ledger has at least the protocol's search calls per run and phase (more = a failed earlier attempt of the same run id): PASS
    Run ids with extra practice searches from failed attempts: {('mem0-platform-off__retrieval__P04', 'practice'): 108}
4a. Any arm with |RIF| >= 0.5: none
5. Nrp at ceiling (>= 0.98) or floor (<= 0.02): ['amem|restudy|test|stored', 'amem|retrieval|test|stored', 'chroma|restudy|test|stored', 'chroma|retrieval|test|stored', 'langmem|retrieval|test|stored', 'mem0-oss-1.0.11|restudy|test|stored', 'mem0-oss-1.0.11|retrieval|test|stored', 'mem0-oss-2.2.1|restudy|test|stored', 'mem0-oss-2.2.1|retrieval|test|stored', 'mem0-platform-off|restudy|test|stored', 'mem0-platform-off|retrieval|test|stored', 'mem0-platform-on|restudy|delayed_test|stored', 'mem0-platform-on|restudy|test|stored', 'mem0-platform-on|retrieval|delayed_test|stored', 'mem0-platform-on|retrieval|test|stored', 'memoryos|restudy|test|stored', 'memoryos|retrieval|test|stored']
4b. Arms where every persona has the same non-zero RIF sign (inspect 3 personas' raw retrieved lists):
    langmem|restudy|test|ans_judge: [0.284, 0.478, 0.158, 0.319, 0.059, 0.361, 0.236, 0.123, 0.389, 0.333]
    mem0-oss-2.2.1|restudy|test|ret@6: [0.167, 0.167, 0.042, 0.042, 0.125, 0.083, 0.208, 0.167, 0.167, 0.083]
