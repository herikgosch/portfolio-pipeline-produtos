class PipelineError(Exception):
    """Erro esperado do pipeline."""


class ConfigurationError(PipelineError):
    """Configuração ausente, inválida ou insegura."""


class StructuralError(PipelineError):
    """Contrato estrutural de uma fonte não foi atendido."""


class QualityGateError(PipelineError):
    """A qualidade mínima configurada não foi atendida."""


class OutputExistsError(PipelineError):
    """Uma saída existente não pode ser substituída."""


class PublicationError(PipelineError):
    """A publicação não pôde ser concluída de forma segura."""

