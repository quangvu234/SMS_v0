(function () {
  "use strict";

  // Mobile drawer navigation
  const menuBtn = document.getElementById("menu-toggle-btn");
  const sidebar = document.getElementById("app-sidebar");
  const backdrop = document.getElementById("sidebar-backdrop");

  function setDrawerOpen(open) {
    if (!sidebar || !backdrop) return;
    sidebar.classList.toggle("open", open);
    backdrop.classList.toggle("open", open);
    if (menuBtn) {
      menuBtn.setAttribute("aria-expanded", open ? "true" : "false");
    }
  }

  if (menuBtn && sidebar && backdrop) {
    menuBtn.addEventListener("click", function () {
      const isOpen = sidebar.classList.contains("open");
      setDrawerOpen(!isOpen);
    });
    backdrop.addEventListener("click", function () {
      setDrawerOpen(false);
    });
    document.addEventListener("keydown", function (e) {
      if (e.key === "Escape" && sidebar.classList.contains("open")) {
        setDrawerOpen(false);
        menuBtn.focus();
      }
    });
  }

  // Dismiss snackbar messages
  document.querySelectorAll("[data-dismiss-snackbar]").forEach(function (btn) {
    btn.addEventListener("click", function () {
      const bar = btn.closest(".snackbar");
      if (bar) bar.remove();
    });
  });

  // Confirmation dialog for dangerous/important POST actions (focus return + Escape)
  const dialog = document.getElementById("confirm-dialog");
  const dialogMsg = document.getElementById("confirm-dialog-message");
  const dialogOk = document.getElementById("confirm-dialog-ok");
  const dialogCancel = document.getElementById("confirm-dialog-cancel");
  let pendingForm = null;
  let lastTrigger = null;

  function closeConfirmDialog() {
    pendingForm = null;
    if (dialog && dialog.open) {
      dialog.close();
    }
    if (lastTrigger && typeof lastTrigger.focus === "function") {
      lastTrigger.focus();
    }
  }

  if (dialog && dialogMsg && dialogOk && dialogCancel) {
    document.addEventListener("submit", function (e) {
      const form = e.target;
      if (!(form instanceof HTMLFormElement)) return;
      const msg = form.getAttribute("data-confirm");
      if (!msg || form.dataset.confirmed === "1") return;

      e.preventDefault();
      pendingForm = form;
      lastTrigger = document.activeElement;
      dialogMsg.textContent = msg;
      dialog.showModal();
      dialogCancel.focus();
    });

    dialogOk.addEventListener("click", function () {
      if (pendingForm) {
        const form = pendingForm;
        form.dataset.confirmed = "1";
        pendingForm = null;
        dialog.close();
        form.requestSubmit ? form.requestSubmit() : form.submit();
      }
    });

    dialogCancel.addEventListener("click", closeConfirmDialog);

    dialog.addEventListener("cancel", function (e) {
      e.preventDefault();
      closeConfirmDialog();
    });
  }

  // Synchronized cascading filters (Khoa -> Chuyên ngành -> Lớp chuyên ngành)
  document.querySelectorAll("form[data-sync-filters]").forEach(function (form) {
    const khoaSel = form.querySelector("select[name='khoa_id']");
    const cnSel = form.querySelector("select[name='chuyen_nganh_id']");
    const ktsSel = form.querySelector("select[name='khoa_ts_id']");
    const lopSel = form.querySelector("select[name='lop_cn_id']");

    function syncSelects() {
      const khoaVal = khoaSel ? khoaSel.value : "";
      const cnVal = cnSel ? cnSel.value : "";
      const ktsVal = ktsSel ? ktsSel.value : "";

      if (cnSel) {
        Array.from(cnSel.options).forEach(function (opt) {
          if (!opt.value) return;
          const optKhoa = opt.getAttribute("data-khoa-id") || "";
          const visible = !khoaVal || optKhoa === khoaVal;
          opt.hidden = !visible;
          opt.disabled = !visible;
        });
        if (cnSel.selectedOptions[0] && cnSel.selectedOptions[0].disabled) {
          cnSel.value = "";
        }
      }

      if (lopSel) {
        const activeCnVal = cnSel ? cnSel.value : "";
        Array.from(lopSel.options).forEach(function (opt) {
          if (!opt.value) return;
          const optKhoa = opt.getAttribute("data-khoa-id") || "";
          const optCn = opt.getAttribute("data-cn-id") || "";
          const optKts = opt.getAttribute("data-kts-id") || "";
          const visible =
            (!khoaVal || optKhoa === khoaVal) &&
            (!activeCnVal || optCn === activeCnVal) &&
            (!ktsVal || optKts === ktsVal);
          opt.hidden = !visible;
          opt.disabled = !visible;
        });
        if (lopSel.selectedOptions[0] && lopSel.selectedOptions[0].disabled) {
          lopSel.value = "";
        }
      }
    }

    [khoaSel, cnSel, ktsSel].forEach(function (sel) {
      if (sel) sel.addEventListener("change", syncSelects);
    });
    syncSelects();
  });
})();
