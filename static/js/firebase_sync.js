import { initializeApp } from "https://www.gstatic.com/firebasejs/11.1.0/firebase-app.js";
import {
  getAuth,
  createUserWithEmailAndPassword,
  signInWithEmailAndPassword,
  signInWithPopup,
  signInWithRedirect,
  getRedirectResult,
  GoogleAuthProvider,
  updateProfile,
  signOut,
  onAuthStateChanged,
} from "https://www.gstatic.com/firebasejs/11.1.0/firebase-auth.js";
import {
  getFirestore,
  doc,
  setDoc,
  serverTimestamp,
} from "https://www.gstatic.com/firebasejs/11.1.0/firebase-firestore.js";

const firebaseConfig = {
  apiKey: "AIzaSyDJgAJ6cwgbepLg5eVDbE2LdleATFZV26Y",
  authDomain: "homecrew-509d1.firebaseapp.com",
  projectId: "homecrew-509d1",
  storageBucket: "homecrew-509d1.firebasestorage.app",
  messagingSenderId: "860458764332",
  appId: "1:860458764332:web:38a377eafd3560b72f2989",
};

const app = initializeApp(firebaseConfig);
const auth = getAuth(app);
const db = getFirestore(app);
const googleProvider = new GoogleAuthProvider();
googleProvider.setCustomParameters({ prompt: "select_account" });

const PENDING_REDIRECT_KEY = "hc_fb_google_pending";

function withTimeout(promise, ms = 2500) {
  return Promise.race([
    promise,
    new Promise((_, reject) => setTimeout(() => reject(new Error("firebase_timeout")), ms)),
  ]);
}

function setSyncStatus(text, isError = false) {
  const pill = document.getElementById("firebase-sync-pill");
  if (!pill) return;
  pill.hidden = false;
  pill.textContent = text;
  pill.classList.toggle("fb-sync-error", isError);
}

function showInlineAuthAlert(htmlContent) {
  const box = document.getElementById("firebase-auth-alert");
  if (box) {
    box.hidden = false;
    box.innerHTML = htmlContent;
  }
}

function clearInlineAuthAlert() {
  const box = document.getElementById("firebase-auth-alert");
  if (box) {
    box.hidden = true;
    box.innerHTML = "";
  }
}

function attachHiddenField(form, name, value) {
  let input = form.querySelector(`input[name="${name}"]`);
  if (!input) {
    input = document.createElement("input");
    input.type = "hidden";
    input.name = name;
    form.appendChild(input);
  }
  input.value = value || "";
}

function readJsonEl(id) {
  const el = document.getElementById(id);
  if (!el) return null;
  try {
    return JSON.parse(el.textContent || "null");
  } catch {
    return null;
  }
}

async function saveUserToFirestore(uid, profile) {
  if (!uid) return;
  await setDoc(
    doc(db, "users", uid),
    {
      uid,
      fullName: profile.fullName || "",
      email: (profile.email || "").toLowerCase(),
      phone: profile.phone || "",
      role: profile.role === "helper" ? "helper" : "customer",
      address: profile.address || "",
      area: profile.area || "",
      flaskUserId: profile.flaskUserId || null,
      helperProfile: profile.helperProfile || null,
      updatedAt: serverTimestamp(),
      createdAt: profile.createdAt || serverTimestamp(),
    },
    { merge: true }
  );
}

async function saveBookingToFirestore(uid, booking) {
  if (!uid || !booking || !booking.bookingCode) return;
  const payload = {
    bookingCode: String(booking.bookingCode),
    bookingId: Number(booking.bookingId || 0),
    customerUid: uid,
    customerId: Number(booking.customerId || 0),
    customerName: String(booking.customerName || ""),
    customerEmail: String(booking.customerEmail || ""),
    customerPhone: String(booking.customerPhone || ""),
    helperId: Number(booking.helperId || 0),
    helperName: String(booking.helperName || ""),
    serviceName: String(booking.serviceName || ""),
    problemDescription: String(booking.problemDescription || "").slice(0, 1000),
    scheduledDate: String(booking.scheduledDate || ""),
    scheduledTime: String(booking.scheduledTime || ""),
    serviceAddress: String(booking.serviceAddress || "").slice(0, 500),
    estimatedAmount: Number(booking.estimatedAmount || 0),
    budgetMin: booking.budgetMin !== null && booking.budgetMin !== undefined ? Number(booking.budgetMin) : null,
    budgetMax: booking.budgetMax !== null && booking.budgetMax !== undefined ? Number(booking.budgetMax) : null,
    startOtp: String(booking.startOtp || ""),
    status: String(booking.status || "Pending"),
    paymentStatus: String(booking.paymentStatus || "Unpaid"),
    updatedAt: serverTimestamp(),
    createdAt: serverTimestamp(),
  };

  await Promise.all([
    setDoc(doc(db, "bookings", payload.bookingCode), payload, { merge: true }),
    setDoc(doc(db, "users", uid, "bookings", payload.bookingCode), payload, { merge: true }),
  ]);
  setSyncStatus(`Synced ${payload.bookingCode} to Firebase`);
}

function getCsrfToken() {
  return (
    document.querySelector('meta[name="csrf-token"]')?.getAttribute("content") ||
    document.querySelector('input[name="csrf-token"]')?.value ||
    ""
  );
}

async function completeFirebaseGoogleSession(fbUser, role, nextUrl) {
  const idToken = await fbUser.getIdToken();

  const res = await fetch("/auth/firebase-session", {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      "X-CSRFToken": getCsrfToken(),
    },
    body: JSON.stringify({
      id_token: idToken,
      uid: fbUser.uid,
      email: fbUser.email,
      full_name: fbUser.displayName,
      phone: fbUser.phoneNumber,
      photo_url: fbUser.photoURL,
      role: role === "helper" ? "helper" : "customer",
      next_url: nextUrl || "",
    }),
  });
  const data = await res.json();
  if (!res.ok || !data.ok) {
    throw new Error(data.error || "Unable to link Google session with HomeCrew.");
  }

  // Non-blocking Firestore sync so auth succeeds even before Firestore rules are deployed.
  try {
    await saveUserToFirestore(fbUser.uid, {
      fullName: data.user?.full_name || fbUser.displayName || "",
      email: data.user?.email || fbUser.email || "",
      phone: data.user?.phone || fbUser.phoneNumber || "",
      role: data.user?.role || role || "customer",
      address: data.user?.address || "",
      flaskUserId: data.user?.id || null,
    });
  } catch (fsErr) {
    console.warn("Firestore profile sync deferred:", fsErr?.code || fsErr?.message);
  }

  window.location.href = data.redirect_url || "/";
}

function explainFirebaseGoogleError(err) {
  const code = err?.code || "";
  if (code === "auth/unauthorized-domain") {
    if (window.location.hostname === "127.0.0.1") {
      const localhostUrl = `http://localhost:${window.location.port || "5050"}${window.location.pathname}${window.location.search}`;
      showInlineAuthAlert(
        `<div><strong>Domain Not Authorized in Firebase:</strong> <code>127.0.0.1</code> is not in your Firebase Authorized Domains yet. ` +
          `<a href="${localhostUrl}" class="btn btn-primary btn-sm" style="margin-inline-start:0.4rem;">Switch to localhost:5050 &amp; Sign In</a>` +
          `<div style="margin-block-start:0.35rem; font-size:0.82rem;">Or add <code>127.0.0.1</code> under Firebase Console &rarr; Authentication &rarr; Settings &rarr; Authorized domains.</div></div>`
      );
      return;
    }
    showInlineAuthAlert(
      `<span>Add <code>${window.location.hostname}</code> under Firebase Console &rarr; Authentication &rarr; Settings &rarr; Authorized domains.</span>`
    );
    return;
  }
  if (code === "auth/operation-not-allowed") {
    showInlineAuthAlert(
      `<span>Enable <strong>Google</strong> sign-in provider in Firebase Console &rarr; Authentication &rarr; Sign-in method (project <code>homecrew-509d1</code>).</span>`
    );
    return;
  }
  if (code === "auth/popup-closed-by-user") {
    showInlineAuthAlert(`<span>Google Sign-In was closed before completion. Click the button again to continue.</span>`);
    return;
  }
  showInlineAuthAlert(`<span>${err?.message || "Unable to complete Google Sign-In."}</span>`);
}

async function handleGoogleAuth(role, nextUrl, triggerBtn) {
  clearInlineAuthAlert();
  const original = triggerBtn.innerHTML;
  triggerBtn.disabled = true;
  triggerBtn.textContent = "Connecting to Google Sign-In...";
  const safeRole = role === "helper" ? "helper" : "customer";

  try {
    const result = await signInWithPopup(auth, googleProvider);
    await completeFirebaseGoogleSession(result.user, safeRole, nextUrl);
  } catch (err) {
    const code = err?.code || "";
    if (
      code === "auth/popup-blocked" ||
      code === "auth/cancelled-popup-request" ||
      code === "auth/operation-not-supported-in-this-environment"
    ) {
      try {
        sessionStorage.setItem(PENDING_REDIRECT_KEY, JSON.stringify({ role: safeRole, nextUrl: nextUrl || "" }));
        triggerBtn.textContent = "Redirecting to Google Sign-In...";
        await signInWithRedirect(auth, googleProvider);
        return;
      } catch (redirErr) {
        explainFirebaseGoogleError(redirErr);
      }
    } else {
      console.warn("Firebase Google sign-in error:", err);
      explainFirebaseGoogleError(err);
      if (window.showToast) {
        window.showToast("Firebase Auth", err?.message || "Google sign-in could not complete.");
      }
    }
    triggerBtn.disabled = false;
    triggerBtn.innerHTML = original;
  }
}

document.addEventListener("DOMContentLoaded", async () => {
  // 0. Complete any pending signInWithRedirect Google flow automatically
  try {
    const redirResult = await getRedirectResult(auth);
    if (redirResult?.user) {
      let meta = { role: "customer", nextUrl: "" };
      try {
        meta = JSON.parse(sessionStorage.getItem(PENDING_REDIRECT_KEY) || "{}") || meta;
      } catch {
        // ignore storage parse error
      }
      sessionStorage.removeItem(PENDING_REDIRECT_KEY);
      await completeFirebaseGoogleSession(redirResult.user, meta.role || "customer", meta.nextUrl || "");
      return;
    }
  } catch (redirErr) {
    sessionStorage.removeItem(PENDING_REDIRECT_KEY);
    console.warn("Firebase redirect completion error:", redirErr);
    explainFirebaseGoogleError(redirErr);
  }

  // 1. Google Sign-In buttons (Login + Customer & Helper Registration)
  document.querySelectorAll(".firebase-google-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      const roleInput = document.getElementById("expected-role");
      const role = btn.dataset.role || (roleInput ? roleInput.value : "customer");
      const nextInput = document.querySelector('input[name="next"]');
      const nextUrl = btn.dataset.next || (nextInput ? nextInput.value : "");
      handleGoogleAuth(role, nextUrl, btn);
    });
  });

  // 2. Customer & Helper Registration Forms -> Firebase Auth + Firestore users/{uid}
  const custForm = document.querySelector('form[action*="/register/customer"]');
  if (custForm) {
    custForm.addEventListener("submit", async (e) => {
      if (custForm.dataset.fbDone === "1") return;
      if (!custForm.checkValidity()) return;
      e.preventDefault();

      const email = custForm.querySelector('#cust-email')?.value.trim().toLowerCase() || "";
      const password = custForm.querySelector('#cust-pw')?.value || "";
      const fullName = custForm.querySelector('#cust-name')?.value.trim() || "";
      const phone = custForm.querySelector('#cust-phone')?.value.trim() || "";
      const area = custForm.querySelector('#cust-area')?.value.trim() || "";
      const address = custForm.querySelector('#cust-addr')?.value.trim() || "";

      const submitBtn = custForm.querySelector('button[type="submit"]');
      if (submitBtn) submitBtn.disabled = true;
      try {
        let cred;
        try {
          cred = await withTimeout(createUserWithEmailAndPassword(auth, email, password), 2800);
          if (fullName) {
            withTimeout(updateProfile(cred.user, { displayName: fullName }), 1500).catch(() => {});
          }
        } catch (fbErr) {
          if (fbErr?.code === "auth/email-already-in-use") {
            try {
              cred = await withTimeout(signInWithEmailAndPassword(auth, email, password), 2500);
            } catch {
              cred = null;
            }
          } else {
            console.warn("Firebase signup sync skipped:", fbErr?.code || fbErr?.message);
          }
        }
        if (cred?.user) {
          attachHiddenField(custForm, "firebase_uid", cred.user.uid);
          withTimeout(
            saveUserToFirestore(cred.user.uid, {
              fullName,
              email,
              phone,
              role: "customer",
              area,
              address,
            }),
            1500
          ).catch((fsErr) => console.warn("Firestore signup profile deferred:", fsErr?.code || fsErr?.message));
        }
      } catch (err) {
        console.warn("Firebase customer sync error:", err);
      } finally {
        if (submitBtn) submitBtn.disabled = false;
        custForm.dataset.fbDone = "1";
        HTMLFormElement.prototype.submit.call(custForm);
      }
    });
  }

  const helperForm = document.querySelector('form[action*="/register/helper"]');
  if (helperForm) {
    helperForm.addEventListener("submit", async (e) => {
      if (helperForm.dataset.fbDone === "1") return;
      if (!helperForm.checkValidity()) return;
      e.preventDefault();

      const email = helperForm.querySelector('#h-email')?.value.trim().toLowerCase() || "";
      const password = helperForm.querySelector('#h-pw')?.value || "";
      const fullName = helperForm.querySelector('#h-name')?.value.trim() || "";
      const phone = helperForm.querySelector('#h-phone')?.value.trim() || "";
      const loc = helperForm.querySelector('#h-loc')?.value.trim() || "";
      const skills = helperForm.querySelector('#h-skills')?.value.trim() || "";
      const exp = helperForm.querySelector('#h-exp')?.value.trim() || "";
      const chargeType = helperForm.querySelector('#h-charge-type')?.value || "fixed";
      const charge = helperForm.querySelector('#h-charge')?.value.trim() || "";

      const submitBtn = helperForm.querySelector('button[type="submit"]');
      if (submitBtn) submitBtn.disabled = true;
      try {
        let cred;
        try {
          cred = await withTimeout(createUserWithEmailAndPassword(auth, email, password), 2800);
          if (fullName) {
            withTimeout(updateProfile(cred.user, { displayName: fullName }), 1500).catch(() => {});
          }
        } catch (fbErr) {
          if (fbErr?.code === "auth/email-already-in-use") {
            try {
              cred = await withTimeout(signInWithEmailAndPassword(auth, email, password), 2500);
            } catch {
              cred = null;
            }
          } else {
            console.warn("Firebase helper signup sync skipped:", fbErr?.code || fbErr?.message);
          }
        }
        if (cred?.user) {
          attachHiddenField(helperForm, "firebase_uid", cred.user.uid);
          withTimeout(
            saveUserToFirestore(cred.user.uid, {
              fullName,
              email,
              phone,
              role: "helper",
              area: loc,
              address: loc,
              helperProfile: {
                skills,
                experienceYears: Number(exp || 0),
                chargeType,
                serviceCharge: Number(charge || 0),
              },
            }),
            1500
          ).catch((fsErr) => console.warn("Firestore helper profile deferred:", fsErr?.code || fsErr?.message));
        }
      } catch (err) {
        console.warn("Firebase helper sync error:", err);
      } finally {
        if (submitBtn) submitBtn.disabled = false;
        helperForm.dataset.fbDone = "1";
        HTMLFormElement.prototype.submit.call(helperForm);
      }
    });
  }

  // 3. Login Form -> Sign in to Firebase Auth
  const loginForm = document.getElementById("login-form");
  if (loginForm) {
    loginForm.addEventListener("submit", async (e) => {
      if (loginForm.dataset.fbDone === "1") return;
      if (!loginForm.checkValidity()) return;
      e.preventDefault();

      const email = loginForm.querySelector('#login-email')?.value.trim().toLowerCase() || "";
      const password = loginForm.querySelector('#login-pw')?.value || "";
      const submitBtn = loginForm.querySelector('button[type="submit"]');
      if (submitBtn) submitBtn.disabled = true;

      try {
        let cred = null;
        try {
          cred = await withTimeout(signInWithEmailAndPassword(auth, email, password), 2800);
        } catch (fbErr) {
          console.info("Firebase Auth email login check:", fbErr?.code || fbErr?.message);
        }
        if (cred?.user) {
          attachHiddenField(loginForm, "firebase_uid", cred.user.uid);
          try {
            const idToken = await withTimeout(cred.user.getIdToken(), 2000);
            attachHiddenField(loginForm, "firebase_id_token", idToken);
          } catch {
            // fallback to server-side verification
          }
        }
      } catch (err) {
        console.warn("Firebase login sync note:", err);
      } finally {
        if (submitBtn) submitBtn.disabled = false;
        loginForm.dataset.fbDone = "1";
        HTMLFormElement.prototype.submit.call(loginForm);
      }
    });
  }

  // 4. Keep Firebase Auth synced on Logout / Switch Account
  document.querySelectorAll('form[action*="/logout"], form[action*="/switch-account"]').forEach((form) => {
    form.addEventListener("submit", async () => {
      try {
        await signOut(auth);
      } catch {
        // Ignore signout errors
      }
    });
  });

  // 5. Sync authenticated user data & bookings automatically to Cloud Firestore
  onAuthStateChanged(auth, async (fbUser) => {
    const userPayload = readJsonEl("firebase-user-payload");
    const bookingPayload = readJsonEl("firebase-booking-payload");

    if (fbUser && userPayload) {
      try {
        await saveUserToFirestore(fbUser.uid, userPayload);
      } catch (err) {
        console.warn("Firestore user profile sync error:", err?.message || err);
      }
    }

    if (fbUser && bookingPayload) {
      try {
        await saveBookingToFirestore(fbUser.uid, bookingPayload);
      } catch (err) {
        console.warn("Firestore booking sync error:", err?.message || err);
        setSyncStatus("Local booking saved (check Firestore rules for cloud sync)", true);
      }
    } else if (bookingPayload && !fbUser) {
      setSyncStatus("Booking saved locally (sign in with Firebase to cloud-sync)");
    }
  });
});

window.HomeCrewFirebase = {
  app,
  auth,
  db,
  saveUserToFirestore,
  saveBookingToFirestore,
};
