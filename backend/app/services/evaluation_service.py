"""Serviço da ficha de avaliação (EV-01).

A profissional preenche durante a consulta; cada preenchimento é um registro
por paciente e data. O enunciado das perguntas é copiado para o registro, então
editar a ficha depois não reescreve avaliações antigas.
"""

from datetime import UTC, datetime, timedelta
from uuid import UUID

from app.models.evaluation import Evaluation, EvaluationFieldType, EvaluationQuestion
from app.repositories.evaluation import (
    EvaluationQuestionRepository,
    EvaluationRepository,
)
from app.repositories.patient import PatientRepository
from app.schemas.evaluation import (
    AnswerValue,
    EvaluationCreate,
    EvaluationQuestionCreate,
    EvaluationQuestionUpdate,
    EvaluationReorderInput,
    EvaluationUpdate,
)


class PatientNotFoundError(Exception):
    pass


class EvaluationNotFoundError(Exception):
    pass


class EvaluationQuestionNotFoundError(Exception):
    pass


class InvalidAnswerError(Exception):
    """Dado inválido: resposta que não bate com a pergunta, opções insuficientes, data futura."""


S4 = "Avaliação física e diagnóstico da pele"
S5 = "Planejamento do tratamento e recomendações"
_SELECT = EvaluationFieldType.SELECT.value
_MULTI = EvaluationFieldType.MULTI_SELECT.value
_TEXT = EvaluationFieldType.TEXT.value
_LONG = EvaluationFieldType.LONG_TEXT.value

# Ficha de papel da primeira cliente (seções 4 e 5). As seções 1 a 3 ainda não
# foram enviadas; a profissional pode acrescentar perguntas pela tela.
# (seção, título, tipo, opções)
DEFAULT_QUESTIONS: list[tuple[str, str, str, list[str] | None]] = [
    (S4, "Fototipo (Fitzpatrick)", _SELECT,
     ["Tipo I", "Tipo II", "Tipo III", "Tipo IV", "Tipo V", "Tipo VI"]),
    (S4, "Tipo cutâneo (biotipo)", _SELECT, ["Normal", "Oleosa", "Seca", "Mista"]),
    (S4, "Hidratação", _SELECT, ["Hidratada", "Desidratada"]),
    (S4, "Elasticidade", _SELECT, ["Firme", "Flacidez tissular", "Flacidez muscular"]),
    (S4, "Discromias e manchas", _MULTI,
     ["Efélides", "Melasma", "Hipercromia pós-inflamatória", "Acromia"]),
    (S4, "Outras alterações", _MULTI,
     ["Acne / comedões", "Linhas / rugas", "Telangiectasias / rosácea",
      "Celulite / gordura localizada"]),
    (S4, "Observações da avaliação", _LONG, None),
    (S5, "Procedimento(s) proposto(s)", _LONG, None),
    (S5, "Nº estimado de sessões e frequência", _TEXT, None),
    (S5, "Orientações de home care (produtos e uso)", _LONG, None),
    (S5, "Restrições e cuidados pós-sessão", _LONG, None),
]


def _is_empty(value: AnswerValue | None) -> bool:
    if value is None:
        return True
    if isinstance(value, list):
        return not [v for v in value if v and v.strip()]
    return not value.strip()


class EvaluationService:
    def __init__(
        self,
        question_repo: EvaluationQuestionRepository,
        evaluation_repo: EvaluationRepository,
        patient_repo: PatientRepository,
    ) -> None:
        self.question_repo = question_repo
        self.evaluation_repo = evaluation_repo
        self.patient_repo = patient_repo

    # ---------------------------------------------------------------- ficha
    def get_form(self, *, include_inactive: bool = False) -> list[EvaluationQuestion]:
        """Devolve as perguntas; na primeira vez, semeia a ficha padrão.

        Semeia só quando não há nenhuma linha (nem inativa): quem desativou
        tudo de propósito não vê a ficha padrão voltar.
        """
        self.question_repo.lock_seed()
        if self.question_repo.count_all() == 0:
            for idx, (section, title, field_type, options) in enumerate(
                DEFAULT_QUESTIONS
            ):
                self.question_repo.add(
                    EvaluationQuestion(
                        section=section,
                        title=title,
                        field_type=field_type,
                        options=options,
                        is_required=False,
                        order_index=idx,
                        is_active=True,
                    )
                )
        return self.question_repo.list_all(active_only=not include_inactive)

    def create_question(self, data: EvaluationQuestionCreate) -> EvaluationQuestion:
        question = EvaluationQuestion(**data.model_dump())
        return self.question_repo.add(question)

    def update_question(
        self, question_id: UUID, data: EvaluationQuestionUpdate
    ) -> EvaluationQuestion:
        question = self.question_repo.get(question_id)
        if question is None:
            raise EvaluationQuestionNotFoundError
        changes = data.model_dump(exclude_unset=True)
        for field, value in changes.items():
            setattr(question, field, value)
        if question.field_type in (_SELECT, _MULTI):
            opts = [o.strip() for o in (question.options or []) if o and o.strip()]
            if len(opts) < 2:
                raise InvalidAnswerError("Informe ao menos duas opções")
            question.options = opts
        else:
            question.options = None
        self.question_repo.flush()
        return question

    def delete_question(self, question_id: UUID) -> None:
        question = self.question_repo.get(question_id)
        if question is None:
            raise EvaluationQuestionNotFoundError
        # Pode apagar sem medo: avaliações antigas guardam cópia do enunciado.
        self.question_repo.delete(question)
        self.question_repo.flush()

    def reorder_questions(self, data: EvaluationReorderInput) -> None:
        self.question_repo.reorder([(i.id, i.order_index) for i in data.items])

    # ----------------------------------------------------------- avaliações
    def _build_answers(
        self, raw: dict[UUID, AnswerValue]
    ) -> list[dict[str, object]]:
        questions = {q.id: q for q in self.question_repo.list_all(active_only=True)}
        unknown = [qid for qid in raw if qid not in questions]
        if unknown:
            raise InvalidAnswerError("Pergunta inexistente na ficha")

        snapshot: list[dict[str, object]] = []
        for question in questions.values():
            value = raw.get(question.id)
            if _is_empty(value):
                if question.is_required:
                    raise InvalidAnswerError(f"Preencha: {question.title}")
                continue
            snapshot.append(
                {
                    "question_id": str(question.id),
                    "section": question.section,
                    "title": question.title,
                    "field_type": question.field_type,
                    "value": self._clean_value(question, value),
                }
            )
        return snapshot

    @staticmethod
    def _clean_value(question: EvaluationQuestion, value: AnswerValue | None) -> AnswerValue:
        assert value is not None
        ftype = question.field_type
        options = question.options or []
        if ftype == _MULTI:
            if not isinstance(value, list):
                raise InvalidAnswerError(f"Resposta inválida: {question.title}")
            cleaned = [v.strip() for v in value if v and v.strip()]
            if any(v not in options for v in cleaned):
                raise InvalidAnswerError(f"Opção inválida: {question.title}")
            return cleaned
        if isinstance(value, list):
            raise InvalidAnswerError(f"Resposta inválida: {question.title}")
        text = value.strip()
        if ftype == _SELECT and text not in options:
            raise InvalidAnswerError(f"Opção inválida: {question.title}")
        if ftype == EvaluationFieldType.YES_NO.value and text not in ("yes", "no"):
            raise InvalidAnswerError(f"Resposta inválida: {question.title}")
        if len(text) > 4000:
            raise InvalidAnswerError(f"Texto longo demais: {question.title}")
        return text

    @staticmethod
    def _check_not_future(moment: datetime | None) -> datetime:
        now = datetime.now(UTC)
        if moment is None:
            return now
        if moment.tzinfo is None:
            moment = moment.replace(tzinfo=UTC)
        # Folga de um dia: o fuso da profissional pode estar à frente do UTC.
        if moment > now + timedelta(days=1):
            raise InvalidAnswerError("A data da avaliação não pode ser no futuro")
        return moment

    def create_evaluation(self, data: EvaluationCreate) -> Evaluation:
        if self.patient_repo.get(data.patient_id) is None:
            raise PatientNotFoundError
        evaluation = Evaluation(
            patient_id=data.patient_id,
            evaluated_at=self._check_not_future(data.evaluated_at),
            answers=self._build_answers(data.answers),
        )
        return self.evaluation_repo.add(evaluation)

    def update_evaluation(
        self, evaluation_id: UUID, data: EvaluationUpdate
    ) -> Evaluation:
        evaluation = self.evaluation_repo.get(evaluation_id)
        if evaluation is None:
            raise EvaluationNotFoundError
        if data.evaluated_at is not None:
            evaluation.evaluated_at = self._check_not_future(data.evaluated_at)
        if data.answers is not None:
            rebuilt = self._build_answers(data.answers)
            # Respostas de perguntas que hoje estão desativadas continuam no
            # registro: editar uma avaliação antiga não pode apagá-las.
            active_ids = {str(q.id) for q in self.question_repo.list_all()}
            kept = [
                a for a in evaluation.answers if a.get("question_id") not in active_ids
            ]
            evaluation.answers = [*rebuilt, *kept]
        self.evaluation_repo.flush()
        return evaluation

    def get_evaluation(self, evaluation_id: UUID) -> Evaluation:
        evaluation = self.evaluation_repo.get(evaluation_id)
        if evaluation is None:
            raise EvaluationNotFoundError
        return evaluation

    def delete_evaluation(self, evaluation_id: UUID) -> None:
        evaluation = self.get_evaluation(evaluation_id)
        self.evaluation_repo.delete(evaluation)
        self.evaluation_repo.flush()

    def list_for_patient(self, patient_id: UUID) -> list[Evaluation]:
        if self.patient_repo.get(patient_id) is None:
            raise PatientNotFoundError
        return self.evaluation_repo.list_by_patient(patient_id)
