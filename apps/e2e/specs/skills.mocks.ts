export const MOCK_SKILLS = [
    {
        name: 'React',
        description: 'A JavaScript library for building user interfaces',
        learning_path: [{ url: 'https://react.dev', source: 'llm' }],
        category: 'Frontend',
        disabled: false,
        ai_enriched: true,
        enrich_requested: true,
        enrich_error: 'timeout',
    },
    {
        name: 'Python',
        description: 'A programming language',
        learning_path: [],
        category: 'Languages',
        disabled: false,
        ai_enriched: false,
    },
];

export const MOCK_SKILLS_RESPONSE = {
    items: MOCK_SKILLS,
    total: MOCK_SKILLS.length,
    page: 1,
    size: 100,
};
