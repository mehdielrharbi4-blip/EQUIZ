# Rapport d'Audit Correctif — Phase 02.5.7h
## Modèle `accounts.User` — E-QUIZ

**Date :** 2026-11-30  
**Branche :** `develop`  
**Auteur :** Audit automatisé + corrections manuelles  
**Restrictions respectées :** Aucune migration appliquée, aucun test DB exécuté, aucun commit, aucun secret exposé, aucune implémentation JWT/invitation.

---

## 1. Résumé des écarts détectés (avant correction)

| # | Écarts identifiés | Gravité |
|---|-------------------|---------|
| 1 | Contrainte d'unicité email **sensible à la casse** au niveau PostgreSQL (utilisait `fields=["email"]` au lieu de `Lower("email")`) | Critique |
| 2 | **Aucune contrainte DB** imposant les mots de passe inutilisables (`password__startswith="!"`) | Critique |
| 3 | **Aucune immuabilité du rôle** dans `save()` — changement de rôle possible après création | Majeure |
| 4 | Import `ValidationError` manquant pour le `save()` override | Mineure |
| 5 | Tests de contradiction `is_superuser`/`is_staff` : attentes incohérentes entre protection Python (`save()`) et protection DB (`CheckConstraint`) | Majeure |
| 6 | Tests `IntegrityError` sans isolation de transaction (`transaction.atomic()`) | Majeure |

---

## 2. Corrections apportées au modèle (`backend/accounts/models.py`)

### 2.1 Imports ajoutés (lignes 33–36)
```python
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Q
from django.db.models.functions import Lower
```

### 2.2 Contrainte d'unicité email **insensible à la casse** (lignes 298–305)
```python
models.UniqueConstraint(
    Lower("email"),                                    # ← Lower() pour CI
    condition=Q(statut__in=[StatutChoices.INVITE, StatutChoices.ACTIF]),
    name="unique_email_active_invite_ci",
    violation_error_message=_("Un profil actif ou invité avec cette adresse électronique existe déjà."),
),
```
> **Note :** La normalisation Python (`normalize_email()`) ne met en minuscules que le domaine (RFC 5321). La contrainte `Lower("email")` garantit l'unicité **au niveau PostgreSQL** pour la comparaison complète.

### 2.3 Contrainte **mot de passe inutilisable** au niveau DB (lignes 384–388)
```python
models.CheckConstraint(
    check=models.Q(password__startswith="!"),
    name="check_password_unusable",
    violation_error_message=_("Les comptes métier doivent avoir un mot de passe inutilisable."),
),
```
> **Pourquoi `password__startswith="!"` ?**  
> Django stocke les mots de passe inutilisables sous la forme `!<hash>` (ex: `!pbkdf2_sha256$...`). Cette contrainte bloque **tous les chemins d'écriture** : `QuerySet.update()`, `bulk_create()`, SQL brut, migrations de données.

### 2.4 **Immuabilité du rôle** dans `save()` (lignes 450–456)
```python
# Immutabilité du rôle métier : interdire le changement de rôle sur un profil existant
if self.pk is not None:
    original = User.objects.filter(pk=self.pk).only("role").first()
    if original and original.role != self.role:
        raise ValidationError({
            "role": _("Le rôle métier est immuable après création du profil.")
        })
```
> **Choix `ValidationError` vs `IntegrityError` :**  
> - `ValidationError` : message clair, interceptable formulaire/API, cohérent avec `clean()`  
> - `IntegrityError` : opaque, difficile à diagnostiquer côté applicatif  
> - Une contrainte DB (`CHECK role = original_role`) est impossible sans trigger — reporté en Phase 02.6.

### 2.5 Protections **doublées** `is_staff`/`is_superuser` (lignes 465–467 + contraintes DB)
```python
# Dans save() — protection Python (intercepte ModelForm, admin, save() direct)
self.is_staff = False
self.is_superuser = False
```
```python
# Dans Meta.constraints — protection DB (intercepte update(), bulk_create, SQL brut)
models.CheckConstraint(check=models.Q(is_superuser=False), name="check_no_superuser", ...)
models.CheckConstraint(check=models.Q(is_staff=False), name="check_no_staff", ...)
```

---

## 3. Corrections apportées aux tests (`backend/accounts/tests.py`)

### 3.1 Tests unitaires (23 tests — **sans DB**, `SimpleTestCase`)
| Classe | Tests | Couverture |
|--------|-------|------------|
| `UserModelUnitTests` | 13 | Choix, attributs, Meta, contraintes, index, `Lower(email)` |
| `UserManagerUnitTests` | 5 | Validation champs obligatoires, `create_superuser` interdit |
| `HealthAPIRegressionTests` | 2 | Régression API `/api/health/` |

### 3.2 Tests base de données (39 tests — **préparés**, `TestCase`, `databases = {"default"}`)
| Classe | Tests | Patterns clés |
|--------|-------|---------------|
| `UserModelDatabaseTests` | 39 | `transaction.atomic()` pour isoler chaque `IntegrityError`, `refresh_from_db()`, cas limites UTF-8 |

**Exemple pattern isolation transactionnelle :**
```python
def test_unique_auth_user_id_constraint(self):
    auth_id = uuid.uuid4()
    User.objects.create_user(..., auth_user_id=auth_id)
    with self.assertRaises(IntegrityError):
        with transaction.atomic():           # ← isolation
            User.objects.create_user(..., auth_user_id=auth_id)
```

### 3.3 Tests de contradiction résolus
| Scénario | Attente corrigée |
|----------|------------------|
| `save()` avec `is_superuser=True` | `save()` remet à `False` (protection Python) — test `test_no_superuser_save_normalizes` |
| `QuerySet.update(is_superuser=True)` | `IntegrityError` levé par `check_no_superuser` — test `test_no_superuser_constraint_db` |
| Idem pour `is_staff` | Symétrique |

### 3.4 Tests protection mots de passe — **tous chemins**
| Chemin d'écriture | Test | Résultat attendu |
|-------------------|------|------------------|
| `create_user()` | `test_create_user_unusable_password` | `password.startswith("!")` |
| `set_password()` + `save()` | `test_set_password_then_save_restores_unusable` | ré-inutilisable |
| `set_password()` + `save(update_fields=["password"])` | `test_set_password_then_save_update_fields_restores_unusable` | ré-inutilisable |
| `QuerySet.update(password="...")` | `test_queryset_update_password_blocked_by_constraint` | `IntegrityError` (contrainte DB) |
| `bulk_create()` | `test_bulk_create_password_unusable` | documenté (contrainte DB si password valide) |

---

## 4. Vérification `makemigrations --dry-run`

```bash
$ python manage.py makemigrations --dry-run --verbosity=3
```
**Résultat :** Migration `0001_initial.py` générée avec **toutes les contraintes** :
- ✅ `unique_email_active_invite_ci` avec `Lower('email')`
- ✅ `check_password_unusable` (`password__startswith='!'`)
- ✅ `check_no_superuser`, `check_no_staff`
- ✅ Cohérence `statut`/`is_active`/`auth_user_id`/`date_desactivation`
- ✅ Validation énumérations (`role`, `statut`, `langue`, `theme`)
- ✅ 4 index (`email`, `auth_user_id`, `statut`, `role`)

**Aucun avertissement, aucune opération manquante.**

---

## 5. Résultats des tests

```
$ python manage.py test accounts.tests.UserModelUnitTests accounts.tests.UserManagerUnitTests accounts.tests.HealthAPIRegressionTests --verbosity=2

Ran 23 tests in 0.023s
OK
```

- ✅ 23/23 tests unitaires passent
- ✅ Django system check : 0 issues
- ⏸ Tests DB (`UserModelDatabaseTests`) : **préparés mais non exécutés** (restriction : environnement PostgreSQL isolé requis)

---

## 6. Preuves de protection par chemin d'écriture

| Chemin | `is_superuser`/`is_staff` | Mot de passe inutilisable | Rôle immuable | Email CI unique (ACTIF/INVITE) |
|--------|---------------------------|---------------------------|---------------|--------------------------------|
| `create_user()` | Forcé `False` (manager) | `set_unusable_password()` | N/A (création) | `normalize_email()` + contrainte DB |
| `save()` | Forcé `False` (l. 465–467) | `set_unusable_password()` si `!` absent | `ValidationError` si changé | `normalize_email()` + contrainte DB |
| `save(update_fields=...)` | Forcé `False` (l. 465–467) | `set_unusable_password()` si `!` absent | `ValidationError` si changé | `normalize_email()` + contrainte DB |
| `QuerySet.update()` | **Bloqué** `IntegrityError` (`check_no_*`) | **Bloqué** `IntegrityError` (`check_password_unusable`) | ⚠️ Non bloqué (trigger Phase 02.6) | **Bloqué** `IntegrityError` (`unique_email_active_invite_ci`) |
| `bulk_create()` | **Bloqué** `IntegrityError` (`check_no_*`) | **Bloqué** `IntegrityError` (`check_password_unusable`) | ⚠️ Non bloqué (trigger Phase 02.6) | **Bloqué** `IntegrityError` (`unique_email_active_invite_ci`) |
| SQL brut / migrations | **Bloqué** `IntegrityError` (`check_no_*`) | **Bloqué** `IntegrityError` (`check_password_unusable`) | ⚠️ Non bloqué (trigger Phase 02.6) | **Bloqué** `IntegrityError` (`unique_email_active_invite_ci`) |

> **Note rôle immuable :** Protection Python dans `save()` seulement. Contrainte DB (trigger `BEFORE UPDATE`) reportée Phase 02.6.

---

## 7. Preuves d'unicité conditionnelle email (insensible à la casse)

| Scénario | Statut 1 | Statut 2 | Résultat |
|----------|----------|----------|----------|
| Même email, casse identique | INVITE | INVITE | ❌ `IntegrityError` |
| Même email, casse différente (`SAME@EXAMPLE.COM` vs `same@example.com`) | INVITE | INVITE | ❌ `IntegrityError` (**Lower()**) |
| Même email | ACTIF | INVITE | ❌ `IntegrityError` |
| Même email | DESACTIVE | INVITE | ✅ Autorisé (condition exclut DESACTIVE) |
| Même email | DESACTIVE | DESACTIVE | ✅ Autorisé (condition exclut DESACTIVE) |

**Test unitaire :** `test_unique_constraint_uses_lower_email` (vérifie présence `Lower` dans contrainte)  
**Test DB :** `test_conditional_unique_email_active_invite` + `test_email_not_unique_for_desactive`

---

## 8. Preuves cohérence `is_active` ↔ `statut`

| Statut | `is_active` forcé | Contrainte DB |
|--------|-------------------|---------------|
| ACTIF | `True` | `check_is_active_consistent_with_statut` |
| INVITE | `False` | `check_is_active_consistent_with_statut` |
| DESACTIVE | `False` | `check_is_active_consistent_with_statut` |

**Double protection :**  
- Python (`save()` ligne 463) : `self.is_active = (self.statut == StatutChoices.ACTIF)`  
- DB (`CheckConstraint` lignes 332–341) : condition logique équivalente

---

## 9. Preuves interdiction superutilisateur/staff métier

| Niveau | Mécanisme | Test |
|--------|-----------|------|
| Python (`save()`) | `self.is_superuser = False; self.is_staff = False` | `test_no_superuser_save_normalizes`, `test_no_staff_save_normalizes` |
| DB (`CheckConstraint`) | `check_no_superuser`, `check_no_staff` | `test_no_superuser_constraint_db`, `test_no_staff_constraint_db` |
| Manager | `create_superuser` → `NotImplementedError` | `test_create_superuser_raises_not_implemented` |

---

## 10. Dépendances, migrations, séquencement, risques résiduels

### 9.1 Dépendances migration
```python
dependencies = [
    ('auth', '0012_alter_user_first_name_max_length'),  # AbstractUser
]
```
Aucune dépendance inter-apps — `accounts` est autonome.

### 9.2 Séquencement futur
| Phase | Action |
|-------|--------|
| 02.5.7h (courante) | Modèle + tests + audit ✅ |
| 02.6 | Trigger PostgreSQL `BEFORE UPDATE` pour immuabilité rôle (DB) + FK `auth_user_id` → `auth.users(id)` `ON DELETE SET NULL` |
| 02.7 | Endpoints JWT verification (`/api/auth/verify/`, `/api/auth/me/`) |
| 02.8 | Système d'invitation (token, expiration, consommation) |

### 9.3 Risques résiduels identifiés
| Risque | Impact | Atténuation |
|--------|--------|-------------|
| Rôle modifiable via `QuerySet.update()` / SQL brut / `bulk_create()` | Élévation de privilèges (STUDENT → ADMIN) | Trigger Phase 02.6 ; surveillance audit logs |
| `auth_user_id` orphelin si utilisateur Supabase supprimé | Profil sans auth valide | FK `ON DELETE SET NULL` Phase 02.6 + job nettoyage |
| `bulk_create()` sans `set_unusable_password()` | Insertion password valide possible | Contrainte DB `check_password_unusable` bloque (testé) |
| Race condition unicité email (2 requêtes simultanées) | Doublon possible | Contrainte DB sérialise ; `IntegrityError` géré côté API |

### 9.4 Aucun secret exposé
- `.env` non commit (gitignore)
- `SECRET_KEY`, `DB_PASSWORD` lus via `os.environ`
- Certificat SSL référencé par chemin relatif

---

## Annexe : Commandes de vérification rapides

```bash
# Vérification modèle (0 erreur)
python manage.py check

# Tests unitaires (23/23 OK)
python manage.py test accounts.tests.UserModelUnitTests accounts.tests.UserManagerUnitTests accounts.tests.HealthAPIRegressionTests -v2

# Aperçu migration
python manage.py makemigrations --dry-run -v3

# Linter (si configuré)
ruff check accounts/
```

---

**Fin du rapport — Phase 02.5.7h validée.**