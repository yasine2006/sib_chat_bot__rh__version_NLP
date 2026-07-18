"""
actions/actions.py — Custom Rasa Actions (v2)
Simplified: Backend handles DB fetch + formatting
Actions just return Darija acknowledgments
"""

from typing import Any, Text, Dict, List
from rasa_sdk import Action, Tracker
from rasa_sdk.executor import CollectingDispatcher


class ActionLeaveBalance(Action):
    def name(self) -> Text:
        return "action_leave_balance"

    def run(self, dispatcher: CollectingDispatcher, tracker: Tracker, domain: Dict[Text, Any]) -> List[Dict[Text, Any]]:
        dispatcher.utter_message(text="N-checka 3otlti dyalk...")
        return []


class ActionLeaveRequest(Action):
    def name(self) -> Text:
        return "action_leave_request"

    def run(self, dispatcher: CollectingDispatcher, tracker: Tracker, domain: Dict[Text, Any]) -> List[Dict[Text, Any]]:
        dispatcher.utter_message(text="Demande de congé: 3afak ayyam w sbab.")
        return []


class ActionPayroll(Action):
    def name(self) -> Text:
        return "action_payroll"

    def run(self, dispatcher: CollectingDispatcher, tracker: Tracker, domain: Dict[Text, Any]) -> List[Dict[Text, Any]]:
        dispatcher.utter_message(text="Salaire: n-checka 3andek...")
        return []


class ActionContract(Action):
    def name(self) -> Text:
        return "action_contract"

    def run(self, dispatcher: CollectingDispatcher, tracker: Tracker, domain: Dict[Text, Any]) -> List[Dict[Text, Any]]:
        dispatcher.utter_message(text="3a9di: n-checka...")
        return []


class ActionLogistics(Action):
    def name(self) -> Text:
        return "action_logistics"

    def run(self, dispatcher: CollectingDispatcher, tracker: Tracker, domain: Dict[Text, Any]) -> List[Dict[Text, Any]]:
        dispatcher.utter_message(text="Logistique: n-checka...")
        return []


class ActionAssignment(Action):
    def name(self) -> Text:
        return "action_assignment"

    def run(self, dispatcher: CollectingDispatcher, tracker: Tracker, domain: Dict[Text, Any]) -> List[Dict[Text, Any]]:
        dispatcher.utter_message(text="Affectation: n-checka...")
        return []


class ActionProfile(Action):
    def name(self) -> Text:
        return "action_profile"

    def run(self, dispatcher: CollectingDispatcher, tracker: Tracker, domain: Dict[Text, Any]) -> List[Dict[Text, Any]]:
        dispatcher.utter_message(text="Profil: n-checka...")
        return []


class ActionPolicyQuestion(Action):
    def name(self) -> Text:
        return "action_policy_question"

    def run(self, dispatcher: CollectingDispatcher, tracker: Tracker, domain: Dict[Text, Any]) -> List[Dict[Text, Any]]:
        dispatcher.utter_message(text="Politique: n-checka f-chi database...")
        return []


class ActionProcedure(Action):
    def name(self) -> Text:
        return "action_procedure"

    def run(self, dispatcher: CollectingDispatcher, tracker: Tracker, domain: Dict[Text, Any]) -> List[Dict[Text, Any]]:
        dispatcher.utter_message(text="Procédure: n-checka...")
        return []


class ActionFaq(Action):
    def name(self) -> Text:
        return "action_faq"

    def run(self, dispatcher: CollectingDispatcher, tracker: Tracker, domain: Dict[Text, Any]) -> List[Dict[Text, Any]]:
        dispatcher.utter_message(text="FAQ: n-checka...")
        return []
