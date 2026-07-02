
## Contributing

### Contribution Guidelines

1. Fork the repository
2. Create a feature branch (`git checkout -b feature/amazing-feature`)
3. Commit changes (`git commit -m 'Add amazing feature'`)
4. Push to branch (`git push origin feature/amazing-feature`)
5. Open a Pull Request

### Development Workflow

1. Write tests first (TDD approach)
2. Implement feature
3. Ensure all tests pass
4. Update documentation
5. Submit PR with description

### Code Review Checklist

- [ ] Tests pass locally
- [ ] Code follows style guidelines
- [ ] Documentation updated
- [ ] Type hints added
- [ ] No security vulnerabilities
- [ ] Performance considered

Provider-specific dependencies:
```bash
# AWS Bedrock
pip install langchain-aws boto3

# Anthropic
pip install langchain-anthropic

# OpenAI
pip install langchain-openai

# Cohere
pip install langchain-cohere
```

## Troubleshooting

### Common Issues

#### Provider Authentication Failed
```python
# Check environment variables
import os
print(os.getenv("ANTHROPIC_API_KEY"))  # Should not be None

# Verify provider setup
from casefile_parser import LLMProviderManager
manager = LLMProviderManager()
print(manager.get_available_providers())  # Should list available providers
```

#### Schema Loading Error
```python
# Verify schema file exists
import os
schema_path = "schemas/CaseFileSchema.csv"
assert os.path.exists(schema_path), f"Schema not found: {schema_path}"

# Check schema format
import pandas as pd
df = pd.read_csv(schema_path)
required_columns = ['source_node_type', 'relation_type', 'target_node_type']
assert all(col in df.columns for col in required_columns)
```

#### Memory Issues with Large Batches
```python
# Process in smaller chunks
def process_large_dataset(df, parser, chunk_size=10):
    results = []
    for i in range(0, len(df), chunk_size):
        chunk = df.iloc[i:i+chunk_size]
        chunk_results = parser.parse_case_files(chunk)
        results.extend(chunk_results)

        # Optional: Clear memory
        import gc
        gc.collect()

    return results
```

### Debug Mode

Enable detailed logging:
```python
import logging
logging.basicConfig(
    level=logging.DEBUG,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)

# Parser will now output detailed logs
parser = JSONParser()
```

### Performance Optimization

```python
# Enable caching
from functools import lru_cache

@lru_cache(maxsize=100)
def cached_parse(text_hash):
    return parser.call_llm(text)

# Use connection pooling for API calls
import aiohttp
async def batch_parse_async(documents):
    async with aiohttp.ClientSession() as session:
        tasks = [parse_document_async(doc, session) for doc in documents]
        return await asyncio.gather(*tasks)
```
