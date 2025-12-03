Auto-documentation generator (entire repo)

The goal of this project is write documentation for a local repo on disk. 

The tool should be written in python, and accept a path to the local repo. 
We should then use an LLM agent to create a top-level README for the repo that describes the structure of the repo at a high level. 

Additionally, we should create a documentation folder that contains more focused documentation for different parts/modules of the repo. 
The top level documentation may reference this more focused documentation. 

All documentation should be written out to disk at a specified location. The tool should accept this output location as an argument. 

The model that we should use for this implementation is ChatGPT5.1 