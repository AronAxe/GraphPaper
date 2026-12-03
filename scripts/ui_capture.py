"""Capture the settled live interface for documentation and CI artifacts."""


def capture(page,path,*,full_page=True,modal_top=True):
    # Let the application's own timers remove notifications. Captures must not
    # cover controls with success toasts or hide errors by deleting their DOM.
    page.wait_for_function("() => document.querySelectorAll('#toasts .toast').length === 0",timeout=18000)
    page.evaluate("() => window.scrollTo({top:0,left:0,behavior:'instant'})")
    modal=page.locator('.modal')
    has_modal=modal.count()>0
    if has_modal and modal_top:
        modal.evaluate_all("elements => elements.forEach(el => el.scrollTo({top:0,left:0,behavior:'instant'}))")
    page.wait_for_timeout(150)
    # A fixed modal/backdrop covers the viewport, not the full document. A
    # full-page modal shot would append unrelated, unshaded content below it.
    page.screenshot(path=str(path),full_page=full_page and not has_modal)
