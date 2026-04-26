# SiE_Xo Graphify: Enterprise Knowledge Graph Intelligence

from setuptools import setup, find_packages

setup(
    name="sie_x_graphify",
    version="0.1.0",
    description="Enterprise knowledge graph intelligence combining SiE_Xo semantic engine with GraphifyLabs graph technology",
    author="Robin West",
    author_email="robwestz@example.com",
    packages=find_packages(),
    install_requires=[
        # Core dependencies
        "fastapi>=0.104.0",
        "uvicorn>=0.24.0",
        "pydantic>=2.5.0",
        
        # AI/ML dependencies
        "sentence-transformers>=2.2.0",
        "spacy>=3.7.0",
        "transformers>=4.35.0",
        "faiss-cpu>=1.7.0",
        "torch>=2.1.0",
        
        # Graph dependencies
        "networkx>=3.2.0",
        "neo4j>=5.14.0",
        "pyvis>=0.3.0",
        "leidenalg>=0.10.0",
        
        # Enterprise dependencies
        "python-jose[cryptography]>=3.3.0",
        "python-multipart>=0.0.6",
        "redis>=5.0.0",
        "kafka-python>=2.0.0",
        
        # Utilities
        "aiofiles>=23.2.0",
        "httpx>=0.25.0",
        "structlog>=23.2.0",
        "prometheus-client>=0.19.0",
    ],
    extras_require={
        "gpu": ["faiss-gpu>=1.7.0"],
        "dev": ["pytest>=7.4.0", "pytest-asyncio>=0.21.0", "black>=23.0.0"],
    },
    python_requires=">=3.9",
    classifiers=[
        "Development Status :: 4 - Beta",
        "Intended Audience :: Developers",
        "License :: OSI Approved :: MIT License",
        "Programming Language :: Python :: 3.9",
        "Programming Language :: Python :: 3.10",
        "Programming Language :: Python :: 3.11",
    ],
)