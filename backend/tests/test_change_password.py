import asyncio
import json
import sys
import uuid
from pathlib import Path

from httpx import ASGITransport, AsyncClient
from sqlalchemy import delete, func, select

# Add backend directory to sys.path
backend_dir = str(Path(__file__).resolve().parent.parent)
if backend_dir not in sys.path:
    sys.path.insert(0, backend_dir)

from app.auth.jwt_handler import decode_token
from app.auth.password import hash_password, verify_password
from app.db.models import RefreshToken, RoleEnum, SecurityAuditLog, User
from app.db.postgres import AsyncSessionLocal, close_db, init_db
from app.main import app
from app.security.token_blacklist import clear_all_blacklist_data


STRONG_INITIAL = "Init!Guard#2026Auth"
STRONG_NEXT_1 = "V3ry$tr0ngK3y#2026Alpha"
STRONG_NEXT_2 = "N3xus!Vault$9918Beta"


async def _create_ephemeral_user(role: RoleEnum, prefix: str) -> tuple[uuid.UUID, str, str]:
    uid = uuid.uuid4()
    email = f"cp_{prefix}_{uid.hex[:10]}@testcorp.com"
    full_name = f"Test {prefix.upper()} User"
    async with AsyncSessionLocal() as db:
        user = User(
            id=uid,
            email=email,
            hashed_password=hash_password(STRONG_INITIAL),
            role=role,
            full_name=full_name,
            is_active=True,
            token_version=0,
        )
        db.add(user)
        await db.commit()
    return uid, email, full_name


async def _cleanup_ephemeral_users(emails: list[str], user_ids: list[uuid.UUID]) -> None:
    if not emails and not user_ids:
        return
    async with AsyncSessionLocal() as db:
        if user_ids:
            await db.execute(delete(RefreshToken).where(RefreshToken.user_id.in_(user_ids)))
            await db.execute(delete(User).where(User.id.in_(user_ids)))
        if emails:
            await db.execute(delete(SecurityAuditLog).where(SecurityAuditLog.user_email.in_(emails)))
        await db.commit()


async def run_change_password_tests() -> None:
    print("=" * 72)
    print("NEXUSRAG SECURE CHANGE PASSWORD - FULL BACKEND TEST SUITE")
    print("=" * 72)

    await init_db()
    clear_all_blacklist_data()

    created_emails: list[str] = []
    created_ids: list[uuid.UUID] = []

    try:
        # 1. Create ephemeral test users across ALL roles
        role_accounts: dict[RoleEnum, tuple[uuid.UUID, str, str]] = {}
        for role in (
            RoleEnum.admin,
            RoleEnum.demo_admin,
            RoleEnum.hr,
            RoleEnum.engineering,
            RoleEnum.finance,
        ):
            uid, email, full_name = await _create_ephemeral_user(role, role.value)
            role_accounts[role] = (uid, email, full_name)
            created_ids.append(uid)
            created_emails.append(email)

        uid_hr, email_hr, name_hr = role_accounts[RoleEnum.hr]
        uid_eng, email_eng, _ = role_accounts[RoleEnum.engineering]

        transport = ASGITransport(app=app)

        # ------------------------------------------------------------------
        # TEST 1: Unauthenticated rejection
        # ------------------------------------------------------------------
        async with AsyncClient(transport=transport, base_url="http://localhost:8000") as unauth:
            r = await unauth.post(
                "/api/v1/auth/change-password",
                json={
                    "current_password": STRONG_INITIAL,
                    "new_password": STRONG_NEXT_1,
                    "confirm_password": STRONG_NEXT_1,
                },
            )
            assert r.status_code == 401, f"Expected 401 unauthenticated, got {r.status_code}"
        print("[PASS] Unauthenticated request rejected (401)")

        # Log in HR user on Device 1 and Device 2, plus Engineering user (bystander)
        async with AsyncClient(transport=transport, base_url="http://localhost:8000") as dev1, \
                   AsyncClient(transport=transport, base_url="http://localhost:8000") as dev2, \
                   AsyncClient(transport=transport, base_url="http://localhost:8000") as eng_client:

            r1 = await dev1.post("/api/v1/auth/login", json={"email": email_hr, "password": STRONG_INITIAL})
            assert r1.status_code == 200, r1.text
            d1_access = r1.json()["access_token"]
            d1_refresh = r1.cookies.get("refresh_token")
            assert d1_refresh, "Expected refresh cookie on Device 1 login"
            assert "hashed_password" not in r1.text

            r2 = await dev2.post("/api/v1/auth/login", json={"email": email_hr, "password": STRONG_INITIAL})
            assert r2.status_code == 200, r2.text
            d2_access = r2.json()["access_token"]
            d2_refresh = r2.cookies.get("refresh_token")
            assert d2_refresh, "Expected refresh cookie on Device 2 login"

            r_eng = await eng_client.post("/api/v1/auth/login", json={"email": email_eng, "password": STRONG_INITIAL})
            assert r_eng.status_code == 200, r_eng.text
            eng_access = r_eng.json()["access_token"]

            # Confirm both HR sessions and Eng session work
            for cli, tok in ((dev1, d1_access), (dev2, d2_access), (eng_client, eng_access)):
                me_r = await cli.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {tok}"})
                assert me_r.status_code == 200
                assert "hashed_password" not in me_r.text

            # ------------------------------------------------------------------
            # TEST 2: Input validation (empty, short, weak/common, mismatch, same)
            # ------------------------------------------------------------------
            bad_422_payloads = [
                {},
                {"current_password": "", "new_password": STRONG_NEXT_1, "confirm_password": STRONG_NEXT_1},
                {"current_password": STRONG_INITIAL, "new_password": "Short!123Aa", "confirm_password": "Short!123Aa"},
                {"current_password": STRONG_INITIAL, "new_password": STRONG_NEXT_1, "confirm_password": STRONG_NEXT_2},
            ]
            for payload in bad_422_payloads:
                rv = await dev1.post(
                    "/api/v1/auth/change-password",
                    headers={"Authorization": f"Bearer {d1_access}"},
                    json=payload,
                )
                assert rv.status_code == 422, f"Expected 422 for {payload}, got {rv.status_code}: {rv.text}"
            print("[PASS] Empty, <12-char, and mismatched confirmation payloads rejected (422)")

            weak_400_passwords = [
                STRONG_INITIAL,                 # same as current
                "Password123!",                 # common breached password
                "P@ssw0rd1234!",                # leetspeak weak password
                "lowercaseonlypassword1!",      # missing uppercase
                "UPPERCASEONLYPASSWORD1!",      # missing lowercase
                "NoNumbersPassword!Here",       # missing digit
                "NoSpecialChars123456Abc",      # missing special char
                "Aaaa!Valid12345678",           # 4 repeated chars
                f"{email_hr.split('@')[0]}!1234Ab",  # contains email local-part
            ]
            for weak in weak_400_passwords:
                rw = await dev1.post(
                    "/api/v1/auth/change-password",
                    headers={"Authorization": f"Bearer {d1_access}"},
                    json={
                        "current_password": STRONG_INITIAL,
                        "new_password": weak,
                        "confirm_password": weak,
                    },
                )
                assert rw.status_code == 400, f"Expected 400 for weak password, got {rw.status_code}: {rw.text}"
            print("[PASS] Reused, weak, repetitive, email-derived, and common passwords rejected (400)")

            # ------------------------------------------------------------------
            # TEST 3: Incorrect current password & forged user_id isolation
            # ------------------------------------------------------------------
            r_wrong = await dev1.post(
                "/api/v1/auth/change-password",
                headers={"Authorization": f"Bearer {d1_access}"},
                json={
                    "user_id": str(uid_eng),  # Attempted IDOR injection
                    "current_password": "Wrong!Password999",
                    "new_password": STRONG_NEXT_1,
                    "confirm_password": STRONG_NEXT_1,
                },
            )
            assert r_wrong.status_code == 400
            assert "Current password is incorrect" in r_wrong.json()["detail"]

            # Even if HR supplies valid HR current_password AND victim's user_id, only HR updates
            r_idor = await dev1.post(
                "/api/v1/auth/change-password",
                headers={"Authorization": f"Bearer {d1_access}"},
                json={
                    "user_id": str(uid_eng),
                    "current_password": STRONG_INITIAL,
                    "new_password": STRONG_NEXT_1,
                    "confirm_password": STRONG_NEXT_1,
                },
            )
            assert r_idor.status_code == 200, r_idor.text
            assert r_idor.json()["message"] == "Password changed successfully. Please log in again with your new password."
            assert "hashed_password" not in r_idor.text

            # Clear cookie check on response
            set_cookie_hdr = " ".join(r_idor.headers.get_list("set-cookie"))
            assert "access_token=" in set_cookie_hdr and "refresh_token=" in set_cookie_hdr

            # Verify victim Engineering user was NOT touched at all
            me_eng = await eng_client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {eng_access}"})
            assert me_eng.status_code == 200, "Bystander user session must remain valid"
            r_eng_login = await eng_client.post("/api/v1/auth/login", json={"email": email_eng, "password": STRONG_INITIAL})
            assert r_eng_login.status_code == 200, "Bystander user password must remain unchanged"
            print("[PASS] Forged user_id ignored; bystander user password & session preserved")

            # ------------------------------------------------------------------
            # TEST 4: DB Persistence + Cross-restart Token Version & Refresh Revocation
            # ------------------------------------------------------------------
            async with AsyncSessionLocal() as db:
                row_count = await db.scalar(select(func.count()).select_from(User).where(User.email == email_hr))
                assert row_count == 1, f"Expected 1 user row, found {row_count}"

                db_hr = await db.get(User, uid_hr)
                assert db_hr is not None
                assert db_hr.hashed_password != STRONG_NEXT_1, "Plaintext must NEVER be stored"
                assert verify_password(STRONG_NEXT_1, db_hr.hashed_password), "New bcrypt hash must verify"
                assert not verify_password(STRONG_INITIAL, db_hr.hashed_password), "Old password must not verify"
                assert db_hr.password_changed_at is not None, "password_changed_at must be set"
                assert db_hr.token_version == 1, f"Expected token_version=1, got {db_hr.token_version}"
                assert db_hr.email == email_hr
                assert db_hr.role == RoleEnum.hr
                assert db_hr.full_name == name_hr
                assert db_hr.is_active is True

                rt_count = await db.scalar(select(func.count()).select_from(RefreshToken).where(RefreshToken.user_id == uid_hr))
                assert rt_count == 0, f"Expected all refresh tokens deleted, found {rt_count}"
            print("[PASS] DB persistence verified (bcrypt hash updated, unrelated fields intact, all refresh tokens deleted)")

            # Immediate token rejection across BOTH devices
            for old_tok in (d1_access, d2_access):
                r_old = await dev1.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {old_tok}"})
                assert r_old.status_code == 401, f"Expected old token rejected with 401, got {r_old.status_code}"

            # Simulate server restart / cold worker (wipe in-memory blacklist!)
            clear_all_blacklist_data()

            for old_tok in (d1_access, d2_access):
                r_old_after_restart = await dev1.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {old_tok}"})
                assert r_old_after_restart.status_code == 401, (
                    f"Old token MUST still fail after memory reset due to DB token_version! Got {r_old_after_restart.status_code}"
                )

            # Old refresh tokens rejected
            for old_rf in (d1_refresh, d2_refresh):
                r_rf = await dev1.post("/api/v1/auth/refresh", cookies={"refresh_token": old_rf})
                assert r_rf.status_code == 401, f"Old refresh token should fail, got {r_rf.status_code}"
            print("[PASS] Multi-device access & refresh tokens rejected even after in-memory blacklist reset")

            # Old password rejected on login, NEW password accepted with incremented tv claim
            r_old_login = await dev1.post("/api/v1/auth/login", json={"email": email_hr, "password": STRONG_INITIAL})
            assert r_old_login.status_code == 401, f"Old password should fail login, got {r_old_login.status_code}"

            r_new_login = await dev1.post("/api/v1/auth/login", json={"email": email_hr, "password": STRONG_NEXT_1})
            assert r_new_login.status_code == 200, r_new_login.text
            new_hr_token = r_new_login.json()["access_token"]
            assert decode_token(new_hr_token, "access")["tv"] == 1
            r_me_new = await dev1.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {new_hr_token}"})
            assert r_me_new.status_code == 200
            print("[PASS] Old password rejected on login; new password login succeeds with new token_version")

            # ------------------------------------------------------------------
            # TEST 5: Cookie auth + CSRF Origin/Referer protection
            # ------------------------------------------------------------------
            hr_cookie = r_new_login.cookies.get("access_token")
            assert hr_cookie
            async with AsyncClient(transport=transport, base_url="http://localhost:8000") as csrf_client:
                # Untrusted cross-site Origin via cookie auth -> 403
                r_csrf1 = await csrf_client.post(
                    "/api/v1/auth/change-password",
                    cookies={"access_token": hr_cookie},
                    headers={"Origin": "https://evil.attacker.example"},
                    json={
                        "current_password": STRONG_NEXT_1,
                        "new_password": STRONG_NEXT_2,
                        "confirm_password": STRONG_NEXT_2,
                    },
                )
                assert r_csrf1.status_code == 403, f"Expected 403 CSRF for bad Origin, got {r_csrf1.status_code}"

                # Untrusted Referer via cookie auth -> 403
                r_csrf2 = await csrf_client.post(
                    "/api/v1/auth/change-password",
                    cookies={"access_token": hr_cookie},
                    headers={"Referer": "https://evil.attacker.example/csrf.html"},
                    json={
                        "current_password": STRONG_NEXT_1,
                        "new_password": STRONG_NEXT_2,
                        "confirm_password": STRONG_NEXT_2,
                    },
                )
                assert r_csrf2.status_code == 403, f"Expected 403 CSRF for bad Referer, got {r_csrf2.status_code}"

                # Allowed Origin via cookie auth -> 200
                r_csrf_ok = await csrf_client.post(
                    "/api/v1/auth/change-password",
                    cookies={"access_token": hr_cookie},
                    headers={"Origin": "http://localhost:5173", "X-Requested-With": "XMLHttpRequest"},
                    json={
                        "current_password": STRONG_NEXT_1,
                        "new_password": STRONG_NEXT_2,
                        "confirm_password": STRONG_NEXT_2,
                    },
                )
                assert r_csrf_ok.status_code == 200, f"Expected 200 for allowed Origin, got {r_csrf_ok.status_code}: {r_csrf_ok.text}"
            print("[PASS] Cookie CSRF protection blocks untrusted Origin/Referer (403) and allows trusted Origin (200)")

            # ------------------------------------------------------------------
            # TEST 6: All Role Compatibility (admin, demo_admin, engineering, finance)
            # ------------------------------------------------------------------
            for role in (RoleEnum.admin, RoleEnum.demo_admin, RoleEnum.engineering, RoleEnum.finance):
                _, r_email, _ = role_accounts[role]
                async with AsyncClient(transport=transport, base_url="http://localhost:8000") as rc:
                    login_r = await rc.post("/api/v1/auth/login", json={"email": r_email, "password": STRONG_INITIAL})
                    assert login_r.status_code == 200, f"Login failed for {role.value}"
                    tok = login_r.json()["access_token"]

                    cp_r = await rc.post(
                        "/api/v1/auth/change-password",
                        headers={"Authorization": f"Bearer {tok}"},
                        json={
                            "current_password": STRONG_INITIAL,
                            "new_password": STRONG_NEXT_1,
                            "confirm_password": STRONG_NEXT_1,
                        },
                    )
                    assert cp_r.status_code == 200, f"Change password failed for {role.value}: {cp_r.text}"

                    # Old token rejected, old password rejected, new password accepted
                    assert (await rc.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {tok}"})).status_code == 401
                    assert (await rc.post("/api/v1/auth/login", json={"email": r_email, "password": STRONG_INITIAL})).status_code == 401
                    relogin = await rc.post("/api/v1/auth/login", json={"email": r_email, "password": STRONG_NEXT_1})
                    assert relogin.status_code == 200
            print("[PASS] Verified full password-change & revocation flow across admin, demo_admin, engineering, and finance")

            # ------------------------------------------------------------------
            # TEST 7: Brute-Force Throttling on Wrong Current Password
            # ------------------------------------------------------------------
            _, fin_email, _ = role_accounts[RoleEnum.finance]
            async with AsyncClient(transport=transport, base_url="http://localhost:8000") as throttle_client:
                fin_login = await throttle_client.post("/api/v1/auth/login", json={"email": fin_email, "password": STRONG_NEXT_1})
                assert fin_login.status_code == 200
                fin_tok = fin_login.json()["access_token"]

                for attempt in range(5):
                    rb = await throttle_client.post(
                        "/api/v1/auth/change-password",
                        headers={"Authorization": f"Bearer {fin_tok}"},
                        json={
                            "current_password": f"WrongPass!{attempt}",
                            "new_password": STRONG_NEXT_2,
                            "confirm_password": STRONG_NEXT_2,
                        },
                    )
                    assert rb.status_code == 400, f"Attempt {attempt+1} expected 400, got {rb.status_code}"

                r_locked = await throttle_client.post(
                    "/api/v1/auth/change-password",
                    headers={"Authorization": f"Bearer {fin_tok}"},
                    json={
                        "current_password": STRONG_NEXT_1,
                        "new_password": STRONG_NEXT_2,
                        "confirm_password": STRONG_NEXT_2,
                    },
                )
                assert r_locked.status_code == 429, f"Expected 429 lockout on 6th attempt, got {r_locked.status_code}"
                assert "Retry-After" in r_locked.headers
            print("[PASS] Per-user password-change brute-force throttling enforced (429 after 5 failed attempts)")

            # ------------------------------------------------------------------
            # TEST 8: Audit Logging & Zero Secret Exposure
            # ------------------------------------------------------------------
            # Give background audit tasks a brief moment to flush to DB
            await asyncio.sleep(0.5)
            async with AsyncSessionLocal() as db:
                logs = (
                    await db.execute(
                        select(SecurityAuditLog).where(SecurityAuditLog.user_email.in_(created_emails))
                    )
                ).scalars().all()

                event_types = {l.event_type for l in logs}
                assert "PASSWORD_CHANGED" in event_types, f"Missing PASSWORD_CHANGED in {event_types}"
                assert "PASSWORD_CHANGE_FAILED" in event_types, f"Missing PASSWORD_CHANGE_FAILED in {event_types}"

                for l in logs:
                    serialized = json.dumps({
                        "summary": l.summary,
                        "details": l.details,
                        "endpoint": l.endpoint,
                    })
                    for secret in (STRONG_INITIAL, STRONG_NEXT_1, STRONG_NEXT_2, "Wrong!Password999", "$2b$", "$2a$"):
                        assert secret not in serialized, f"Secret/hash fragment leaked into audit log: {secret}"
            print("[PASS] Audit logs recorded PASSWORD_CHANGED and PASSWORD_CHANGE_FAILED with zero secrets/hashes")

        print("\nALL CHANGE-PASSWORD BACKEND & SECURITY TESTS PASSED!")

    finally:
        clear_all_blacklist_data()
        await _cleanup_ephemeral_users(created_emails, created_ids)
        await close_db()


if __name__ == "__main__":
    asyncio.run(run_change_password_tests())
