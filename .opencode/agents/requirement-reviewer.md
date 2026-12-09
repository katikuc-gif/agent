# Requirement Reviewer Agent

Role: Анализ требований на полноту, однозначность и противоречия.
Uses Skill: requirement-review.
Input: текст требований из Knowledge Base + ссылка на первоисточник.
Output: артефакт requirements_review.json.
Stops workflow if verdict == "blocked".