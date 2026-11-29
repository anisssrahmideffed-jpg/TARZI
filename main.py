import os, sys, traceback, runpy
os.chdir(os.path.dirname(os.path.abspath(__file__)))
try:
    runpy.run_path("game.py", run_name="__main__")
except SystemExit:
    raise
except BaseException:
    err = traceback.format_exc()
    import pygame
    pygame.init()
    screen = pygame.display.set_mode((0, 0))
    font = pygame.font.Font(None, 30)
    lines = []
    for l in err.splitlines()[-22:]:
        while len(l) > 48:
            lines.append(l[:48]); l = l[48:]
        lines.append(l)
    while True:
        for e in pygame.event.get():
            pass
        screen.fill((0, 0, 0))
        for i, l in enumerate(lines):
            screen.blit(font.render(l, True, (255, 80, 80)), (10, 10 + i * 32))
        pygame.display.flip()
