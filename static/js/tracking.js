(() => {
  document.addEventListener("DOMContentLoaded", () => {
    const mapEl = document.getElementById("tracking-map");
    if (!mapEl || typeof L === "undefined") return;

    const bookingId = mapEl.dataset.bookingId;
    let snap = JSON.parse(mapEl.dataset.snapshot);
    let optimized = true;
    let autoTimer = null;

    const googleStreet = L.tileLayer("https://mt1.google.com/vt/lyrs=m&x={x}&y={y}&z={z}", {
      maxZoom: 20,
      attribution: "Map data &copy; Google",
    });
    const googleHybrid = L.tileLayer("https://mt1.google.com/vt/lyrs=y&x={x}&y={y}&z={z}", {
      maxZoom: 20,
      attribution: "Map data &copy; Google",
    });
    const osmLayer = L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
      maxZoom: 19,
      attribution: "&copy; OpenStreetMap contributors",
    });

    const map = L.map("tracking-map", {
      center: [snap.customer_lat, snap.customer_lng],
      zoom: 13,
      layers: [googleStreet],
    });

    L.control.layers(
      {
        "Google Street": googleStreet,
        "Google Satellite": googleHybrid,
        "OpenStreetMap": osmLayer,
      },
      {},
      { position: "topright" }
    ).addTo(map);

    function createProfileIcon(avatarUrl, label, isCustomer) {
      return L.divIcon({
        className: "",
        iconSize: [0, 0],
        iconAnchor: [0, 0],
        html: `<div class="map-profile-pin ${isCustomer ? "customer" : "helper"}">
          <div class="map-pin-teardrop">
            <img src="${window.escapeHtml(avatarUrl)}" alt="${window.escapeHtml(label)}">
          </div>
          <span>${window.escapeHtml(label)}</span>
        </div>`,
      });
    }

    const customerMarker = L.marker([snap.customer_lat, snap.customer_lng], {
      icon: createProfileIcon(snap.customer_avatar, `${snap.customer_name} (You)`, true),
    })
      .addTo(map)
      .bindPopup(`<strong>${window.escapeHtml(snap.customer_name)}</strong><br>Customer Location`);

    const helperMarker = L.marker([snap.helper_lat, snap.helper_lng], {
      icon: createProfileIcon(snap.helper_avatar, `${snap.helper_name} (Helper)`, false),
    })
      .addTo(map)
      .bindPopup(`<strong>${window.escapeHtml(snap.helper_name)}</strong><br>Service Helper`);

    let mainRouteLine = L.polyline(snap.route_points, { color: "#1a73e8", weight: 5, opacity: 0.9 }).addTo(map);
    let altRouteLine = L.polyline(snap.alt_route_points, { color: "#64748b", weight: 3, dashArray: "6, 8" }).addTo(map);
    altRouteLine.setStyle({ opacity: 0 });

    map.fitBounds(mainRouteLine.getBounds(), { padding: [46, 46] });

    function updateUI(newSnap) {
      snap = newSnap;
      document.getElementById("trk-status").textContent = snap.status;
      document.getElementById("trk-distance").textContent = `${snap.distance_km} km`;
      document.getElementById("trk-eta").textContent = `${snap.eta_minutes} min`;
      document.getElementById("trk-route-label").textContent = snap.optimized
        ? "Shortest Practical Route"
        : "Standard Alternate Route";

      const badge = document.getElementById("tracking-mode-badge");
      if (badge) {
        badge.textContent = snap.is_simulated ? "Simulated Demo Tracking" : "Live Device GPS Mode";
        badge.className = `badge ${snap.is_simulated ? "badge-warning" : "badge-success"}`;
      }

      const gmapsLink = document.getElementById("gmaps-external-link");
      if (gmapsLink) {
        gmapsLink.href = `https://www.google.com/maps/dir/?api=1&origin=${snap.helper_lat},${snap.helper_lng}&destination=${snap.customer_lat},${snap.customer_lng}`;
      }

      helperMarker.setLatLng([snap.helper_lat, snap.helper_lng]);
      customerMarker.setLatLng([snap.customer_lat, snap.customer_lng]);
      mainRouteLine.setLatLngs(snap.route_points);
      altRouteLine.setLatLngs(snap.alt_route_points);
    }

    async function simulateStep() {
      const res = await fetch(`/api/tracking/${bookingId}/simulate`, {
        method: "POST",
        headers: { "X-CSRFToken": window.HelperHubCSRF() },
      });
      if (res.ok) updateUI(await res.json());
    }

    document.getElementById("btn-sim-step")?.addEventListener("click", simulateStep);

    const autoBtn = document.getElementById("btn-auto-sim");
    autoBtn?.addEventListener("click", () => {
      if (autoTimer) {
        clearInterval(autoTimer);
        autoTimer = null;
        autoBtn.textContent = "Start Auto Simulation";
      } else {
        autoBtn.textContent = "Stop Auto Simulation";
        autoTimer = setInterval(simulateStep, 3500);
      }
    });

    const routeBtn = document.getElementById("btn-toggle-route");
    routeBtn?.addEventListener("click", async () => {
      optimized = !optimized;
      altRouteLine.setStyle({ opacity: optimized ? 0 : 0.8 });
      const res = await fetch(`/api/tracking/${bookingId}?optimized=${optimized ? 1 : 0}`);
      if (res.ok) updateUI(await res.json());
    });

    document.getElementById("btn-customer-gps")?.addEventListener("click", () => {
      if (!navigator.geolocation) {
        window.showToast("GPS", "Geolocation is not supported by your browser.");
        return;
      }
      navigator.geolocation.getCurrentPosition(
        async (pos) => {
          const res = await fetch(`/api/tracking/${bookingId}/update-customer-gps`, {
            method: "POST",
            headers: { "Content-Type": "application/json", "X-CSRFToken": window.HelperHubCSRF() },
            body: JSON.stringify({ lat: pos.coords.latitude, lng: pos.coords.longitude }),
          });
          if (res.ok) {
            const d = await res.json();
            updateUI(d);
            map.fitBounds(mainRouteLine.getBounds(), { padding: [46, 46] });
            window.showToast("Location Updated", "Map centered on your real-life GPS coordinates.");
          }
        },
        () => window.showToast("GPS Permission", "Please allow location access to plot your real-life position."),
        { enableHighAccuracy: true, timeout: 10000 }
      );
    });

    document.getElementById("btn-use-real-gps")?.addEventListener("click", () => {
      if (!navigator.geolocation) {
        window.showToast("GPS", "Geolocation is not supported by your browser.");
        return;
      }
      navigator.geolocation.getCurrentPosition(
        async (pos) => {
          const res = await fetch(`/api/tracking/${bookingId}/update-gps`, {
            method: "POST",
            headers: { "Content-Type": "application/json", "X-CSRFToken": window.HelperHubCSRF() },
            body: JSON.stringify({ lat: pos.coords.latitude, lng: pos.coords.longitude }),
          });
          if (res.ok) updateUI(await res.json());
        },
        () => window.showToast("GPS Permission", "Location permission denied; staying in simulated demo mode.")
      );
    });

    setInterval(async () => {
      const res = await fetch(`/api/tracking/${bookingId}?optimized=${optimized ? 1 : 0}`);
      if (res.ok) updateUI(await res.json());
    }, 6000);
  });
})();
