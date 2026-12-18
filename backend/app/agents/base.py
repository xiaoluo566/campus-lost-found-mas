from abc import ABC, abstractmethod
from typing import Generic, TypeVar

from app.domain.enums import AgentRole

Context = TypeVar("Context")
Observation = TypeVar("Observation")
Decision = TypeVar("Decision")
Result = TypeVar("Result")


class AbstractAgent(ABC, Generic[Context, Observation, Decision, Result]):
    role: AgentRole

    @property
    def agent_id(self) -> str:
        return type(self).__name__

    def run_cycle(self, context: Context) -> Result:
        observation = self.perceive(context)
        return self.act(self.decide(observation), context)

    @abstractmethod
    def perceive(self, context: Context) -> Observation: ...

    @abstractmethod
    def decide(self, observation: Observation) -> Decision: ...

    @abstractmethod
    def act(self, decision: Decision, context: Context) -> Result: ...
