"""Four local editors share the full scan; failures are isolated before publishing."""

def editors():
    from offline import local_drafts
    from close_editor import close_drafts
    from rate_editor import drafts as rates
    from flow_editor import drafts as flows
    return (('Yerel editör',local_drafts), ('Veri editörü',close_drafts),
            ('Faiz karar editörü',rates), ('Fon ve enerji editörü',flows))

def guarded(label, factory, diagnostics):
    count = 0
    try:
        for draft in factory():
            count += 1
            diagnostics[label] = {'drafts':count,'status':'taslak üretildi'}
            yield label, draft
        diagnostics[label] = {'drafts':count,'status':'tamamlandı' if count else 'uygun taslak yok'}
    except Exception as error:
        # Do not expose source contents or stop other editors on malformed input.
        diagnostics[label] = {'drafts':count,'status':'hata','error':type(error).__name__}
        print(label, type(error).__name__)

def drafts(items, diagnostics):
    for label, editor in editors():
        yield from guarded(label, lambda editor=editor:editor(items), diagnostics)
