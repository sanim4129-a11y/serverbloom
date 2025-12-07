import os
import logging
from typing import Dict, Any, List, Optional
from crewai import Agent, Task, Crew, Process

logger = logging.getLogger(__name__)

class CodingCrew:
    """Enhanced autonomous coding crew with specialized agents"""
    
    def __init__(self, user_request: str, provider: str = "openai", model: str = "gpt-4"):
        self.user_request = user_request
        self.provider = provider
        self.model = model
        self.verbose = os.getenv("VERBOSE", "false").lower() in ("true", "1", "yes")
        
    async def execute(self) -> Dict[str, Any]:
        """Execute the complete coding workflow"""
        try:
            # Build LLM instance
            llm = self._build_llm()
            
            # Create specialized agents
            research_agent = self._create_research_agent(llm)
            architect_agent = self._create_architect_agent(llm)
            developer_agent = self._create_developer_agent(llm)
            qa_agent = self._create_qa_agent(llm)
            deployment_agent = self._create_deployment_agent(llm)
            
            # Create sequential tasks
            research_task = self._create_research_task(research_agent)
            design_task = self._create_design_task(architect_agent, [research_task])
            development_task = self._create_development_task(developer_agent, [design_task])
            testing_task = self._create_testing_task(qa_agent, [development_task])
            deployment_task = self._create_deployment_task(deployment_agent, [testing_task])
            
            # Assemble and run crew
            crew = Crew(
                agents=[
                    research_agent, 
                    architect_agent, 
                    developer_agent, 
                    qa_agent,
                    deployment_agent
                ],
                tasks=[
                    research_task,
                    design_task, 
                    development_task, 
                    testing_task,
                    deployment_task
                ],
                process=Process.sequential,
                verbose=self.verbose,
                memory=True
            )
            
            result = crew.kickoff()
            return {
                "raw_result": str(result),
                "success": True,
                "agents_used": 5,
                "workflow_completed": True
            }
            
        except Exception as e:
            logger.error(f"Crew execution failed: {str(e)}")
            return {
                "success": False,
                "error": str(e),
                "raw_result": None
            }
    
    def _build_llm(self):
        """Build LLM instance based on provider"""
        provider = self.provider.lower()
        
        if provider == "openai":
            from langchain_openai import ChatOpenAI
            return ChatOpenAI(
                model=self.model,
                temperature=0.1,
                max_tokens=4000
            )
        elif provider == "anthropic":
            from langchain_anthropic import ChatAnthropic
            return ChatAnthropic(
                model=self.model,
                temperature=0.1,
                max_tokens=4000
            )
        elif provider == "ollama":
            from langchain_community.chat_models import ChatOllama
            return ChatOllama(
                model=self.model,
                temperature=0.1
            )
        else:
            # Fallback to OpenAI
            from langchain_openai import ChatOpenAI
            return ChatOpenAI(
                model="gpt-4",
                temperature=0.1,
                max_tokens=4000
            )
    
    def _create_research_agent(self, llm) -> Agent:
        """Create research agent for requirement analysis"""
        return Agent(
            role="Senior Software Researcher",
            goal="Analyze requirements and research best practices, tools, and architectures",
            backstory="""You are an experienced software researcher with deep knowledge of 
            modern technologies, frameworks, and best practices. You excel at understanding 
            complex requirements and identifying the optimal technology stack.""",
            llm=llm,
            allow_code_execution=False,
            verbose=self.verbose,
            max_iter=3
        )
    
    def _create_architect_agent(self, llm) -> Agent:
        """Create software architect agent"""
        return Agent(
            role="Software Architect",
            goal="Design robust, scalable, and maintainable software architecture",
            backstory="""You are a seasoned software architect with expertise in designing 
            complex systems. You create detailed technical specifications, database designs, 
            API schemas, and system architecture diagrams.""",
            llm=llm,
            allow_code_execution=False,
            verbose=self.verbose,
            max_iter=4
        )
    
    def _create_developer_agent(self, llm) -> Agent:
        """Create senior developer agent"""
        return Agent(
            role="Senior Full-Stack Developer",
            goal="Write clean, efficient, production-ready code following best practices",
            backstory="""You are an expert full-stack developer with years of experience 
            building scalable applications. You write maintainable code with proper error 
            handling, documentation, and following PEP standards for Python.""",
            llm=llm,
            allow_code_execution=True,
            verbose=self.verbose,
            max_iter=8
        )
    
    def _create_qa_agent(self, llm) -> Agent:
        """Create QA engineer agent"""
        return Agent(
            role="QA Automation Engineer",
            goal="Ensure code quality through comprehensive testing and validation",
            backstory="""You are a meticulous QA engineer specializing in test automation. 
            You write comprehensive unit tests, integration tests, and validate code 
            functionality, performance, and security.""",
            llm=llm,
            allow_code_execution=True,
            verbose=self.verbose,
            max_iter=5
        )
    
    def _create_deployment_agent(self, llm) -> Agent:
        """Create deployment specialist agent"""
        return Agent(
            role="DevOps and Deployment Specialist",
            goal="Create deployment scripts, Docker configurations, and CI/CD pipelines",
            backstory="""You are a DevOps expert specializing in application deployment, 
            containerization, and infrastructure automation. You create production-ready 
            deployment configurations.""",
            llm=llm,
            allow_code_execution=False,
            verbose=self.verbose,
            max_iter=3
        )
    
    def _create_research_task(self, agent: Agent) -> Task:
        """Create research task"""
        return Task(
            description=f"""Research and analyze the following requirement: 
            "{self.user_request}"
            
            Provide:
            1. Technology stack recommendations
            2. Architecture considerations
            3. Potential challenges and solutions
            4. Best practices for implementation""",
            agent=agent,
            expected_output="Comprehensive research report in markdown format"
        )
    
    def _create_design_task(self, agent: Agent, context: List[Task]) -> Task:
        """Create architecture design task"""
        return Task(
            description="""Based on the research, create a detailed software architecture design including:
            1. System architecture diagram description
            2. Database schema design
            3. API specifications (if applicable)
            4. File/folder structure
            5. Technology stack justification""",
            agent=agent,
            context=context,
            expected_output="Detailed technical design document in markdown"
        )
    
    def _create_development_task(self, agent: Agent, context: List[Task]) -> Task:
        """Create development task"""
        return Task(
            description="""Implement the complete application based on the design:
            1. Write all necessary Python files
            2. Include proper error handling
            3. Add documentation and comments
            4. Follow PEP 8 standards
            5. Create configuration files
            6. Include requirements.txt""",
            agent=agent,
            context=context,
            expected_output="Complete Python application with all necessary files"
        )
    
    def _create_testing_task(self, agent: Agent, context: List[Task]) -> Task:
        """Create testing task"""
        return Task(
            description="""Create and run comprehensive tests:
            1. Write unit tests for all major functions
            2. Create integration tests
            3. Validate code functionality
            4. Performance testing
            5. Security checks""",
            agent=agent,
            context=context,
            expected_output="Test suite with execution results and validation report"
        )
    
    def _create_deployment_task(self, agent: Agent, context: List[Task]) -> Task:
        """Create deployment task"""
        return Task(
            description="""Create deployment configuration:
            1. Dockerfile and docker-compose.yml
            2. Deployment scripts
            3. Environment configuration
            4. CI/CD pipeline configuration
            5. Server deployment instructions""",
            agent=agent,
            context=context,
            expected_output="Complete deployment package with configurations and scripts"
        )