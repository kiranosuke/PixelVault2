# Slide Puzzle
# By Al Sweigart al@inventwithpython.com
# http://inventwithpython.com/pygame
# Creative Commons BY-NC-SA 3.0 US

import pygame, sys, random
from pygame.locals import *

# Создаем константы (можете поэкспериментировать с разными значениями)
BOARDWIDTH = 4  # количество колонок на доске
BOARDHEIGHT = 4  # количество рядов на доске
TILESIZE = 80
WINDOWWIDTH = 640
WINDOWHEIGHT = 480
FPS = 30
BLANK = None

#                 R    G    B
# Цвета
BLACK = (0, 0, 0)
WHITE = (255, 255, 255)
BRIGHTBLUE = (0, 50, 255)
DARKTURQUOISE = (3, 54, 73)
GREEN = (0, 204, 0)

BGCOLOR = DARKTURQUOISE
TILECOLOR = GREEN
TEXTCOLOR = WHITE
BORDERCOLOR = BRIGHTBLUE
BASICFONTSIZE = 20

BUTTONCOLOR = WHITE
BUTTONTEXTCOLOR = BLACK
MESSAGECOLOR = WHITE

XMARGIN = int((WINDOWWIDTH - (TILESIZE * BOARDWIDTH + (BOARDWIDTH - 1))) / 2)
YMARGIN = int((WINDOWHEIGHT - (TILESIZE * BOARDHEIGHT + (BOARDHEIGHT - 1))) / 2)

UP = 'up'
DOWN = 'down'
LEFT = 'left'
RIGHT = 'right'


def main():
    global FPSCLOCK, DISPLAYSURF, BASICFONT, RESET_SURF, RESET_RECT, NEW_SURF, NEW_RECT, SOLVE_SURF, SOLVE_RECT

    pygame.init()
    FPSCLOCK = pygame.time.Clock()
    DISPLAYSURF = pygame.display.set_mode((WINDOWWIDTH, WINDOWHEIGHT))
    pygame.display.set_caption('Slide Puzzle')
    BASICFONT = pygame.font.Font('freesansbold.ttf', BASICFONTSIZE)

    # Сохраняем кнопки опций и их прямоугольники
    RESET_SURF, RESET_RECT = makeText('Reset', TEXTCOLOR, TILECOLOR, WINDOWWIDTH - 120, WINDOWHEIGHT - 90)
    NEW_SURF, NEW_RECT = makeText('New Game', TEXTCOLOR, TILECOLOR, WINDOWWIDTH - 120, WINDOWHEIGHT - 60)
    SOLVE_SURF, SOLVE_RECT = makeText('Solve', TEXTCOLOR, TILECOLOR, WINDOWWIDTH - 120, WINDOWHEIGHT - 30)

    mainBoard, solutionSeq = generateNewPuzzle(80)
    SOLVEDBOARD = getStartingBoard()  # решенная доска в исходном состоянии
    allMoves = []  # список ходов, сделанных из решенной конфигурации

    while True:  # главный игровой цикл
        slideTo = None  # направление движения тайла (если есть)
        msg = ''  # сообщение в левом верхнем углу
        if mainBoard == SOLVEDBOARD:
            msg = 'Solved!'

        drawBoard(mainBoard, msg)

        checkForQuit()
        for event in pygame.event.get():  # цикл обработки событий
            if event.type == MOUSEBUTTONUP:
                spotx, spoty = getSpotClicked(mainBoard, event.pos[0], event.pos[1])

                if (spotx, spoty) == (None, None):
                    # Проверяем клик по кнопкам управления
                    if RESET_RECT.collidepoint(event.pos):
                        resetAnimation(mainBoard, allMoves)  # кнопка Reset
                        allMoves = []
                    elif NEW_RECT.collidepoint(event.pos):
                        mainBoard, solutionSeq = generateNewPuzzle(80)  # кнопка New Game
                        allMoves = []
                    elif SOLVE_RECT.collidepoint(event.pos):
                        resetAnimation(mainBoard, solutionSeq + allMoves)  # кнопка Solve
                        allMoves = []
                else:
                    # Проверяем клик по соседней с пустым местом плитке для перемещения
                    boardx, boardy = getLeftTopOfTile(spotx, spoty)
                    # Вычисляем координаты пустой ячейки
                    blankx, blanky = getBlankPosition(mainBoard)
                    if spotx == blankx + 1 and spoty == blanky:
                        slideTo = LEFT
                    elif spotx == blankx - 1 and spoty == blanky:
                        slideTo = RIGHT
                    elif spotx == blankx and spoty == blanky + 1:
                        slideTo = UP
                    elif spotx == blankx and spoty == blanky - 1:
                        slideTo = DOWN

            elif event.type == KEYUP:
                # Управление с клавиатуры (стрелки)
                if event.key in (K_LEFT, K_a) and isValidMove(mainBoard, LEFT):
                    slideTo = LEFT
                elif event.key in (K_RIGHT, K_d) and isValidMove(mainBoard, RIGHT):
                    slideTo = RIGHT
                elif event.key in (K_UP, K_w) and isValidMove(mainBoard, UP):
                    slideTo = UP
                elif event.key in (K_DOWN, K_s) and isValidMove(mainBoard, DOWN):
                    slideTo = DOWN

        if slideTo:
            slideAnimation(mainBoard, slideTo, 'Click to slide or press arrow keys.', 8)  # анимация перемещения
            makeMove(mainBoard, slideTo)
            allMoves.append(slideTo)  # записываем ход в историю

        pygame.display.update()
        FPSCLOCK.tick(FPS)


def terminate():
    pygame.quit()
    sys.exit()


def checkForQuit():
    for event in pygame.event.get(QUIT):  # получаем все события QUIT
        terminate()  # завершаем программу, если они есть
    for event in pygame.event.get(KEYUP):  # проверяем события KEYUP на выход по Esc
        if event.key == K_ESCAPE:
            terminate()
        pygame.event.post(event)  # возвращаем остальные события обратно в очередь


def getStartingBoard():
    # Возвращает структуру данных доски в решенном состоянии (1-15, затем None)
    counter = 1
    board = []
    for x in range(BOARDWIDTH):
        column = []
        for y in range(BOARDHEIGHT):
            column.append(counter)
            counter += 1
        board.append(column)

    board[BOARDWIDTH - 1][BOARDHEIGHT - 1] = BLANK
    return board


def getBlankPosition(board):
    # Возвращает координаты x и y пустой ячейки
    for x in range(BOARDWIDTH):
        for y in range(BOARDHEIGHT):
            if board[x][y] == BLANK:
                return (x, y)


def makeMove(board, move):
    # Выполняет ход (меняет местами тайл и пустую ячейку) без анимации
    blankx, blanky = getBlankPosition(board)

    if move == UP:
        board[blankx][blanky], board[blankx][blanky + 1] = board[blankx][blanky + 1], board[blankx][blanky]
    elif move == DOWN:
        board[blankx][blanky], board[blankx][blanky - 1] = board[blankx][blanky - 1], board[blankx][blanky]
    elif move == LEFT:
        board[blankx][blanky], board[blankx + 1][blanky] = board[blankx + 1][blanky], board[blankx][blanky]
    elif move == RIGHT:
        board[blankx][blanky], board[blankx - 1][blanky] = board[blankx - 1][blanky], board[blankx][blanky]


def isValidMove(board, move):
    blankx, blanky = getBlankPosition(board)
    return (move == UP and blanky != BOARDHEIGHT - 1) or \
        (move == DOWN and blanky != 0) or \
        (move == LEFT and blankx != BOARDWIDTH - 1) or \
        (move == RIGHT and blankx != 0)


def getRandomMove(board):
    # Возвращает случайное допустимое направление хода
    validMoves = []
    for move in [UP, DOWN, LEFT, RIGHT]:
        if isValidMove(board, move):
            validMoves.append(move)
    return random.choice(validMoves)


def getLeftTopOfTile(tileX, tileY):
    left = XMARGIN + (tileX * TILESIZE) + (tileX - 1)
    top = YMARGIN + (tileY * TILESIZE) + (tileY - 1)
    return (left, top)


def getSpotClicked(board, x, y):
    # Преобразует координаты мыши на экране в координаты доски (X, Y)
    for tileX in range(BOARDWIDTH):
        for tileY in range(BOARDHEIGHT):
            left, top = getLeftTopOfTile(tileX, tileY)
            tileRect = pygame.Rect(left, top, TILESIZE, TILESIZE)
            if tileRect.collidepoint(x, y):
                return (tileX, tileY)
    return (None, None)


def drawTile(tilex, tiley, number, adjX=0, adjY=0):
    left, top = getLeftTopOfTile(tilex, tiley)
    pygame.draw.rect(DISPLAYSURF, TILECOLOR, (left + adjX, top + adjY, TILESIZE, TILESIZE))
    textSurf = BASICFONT.render(str(number), True, TEXTCOLOR)
    textRect = textSurf.get_rect()
    textRect.center = left + int(TILESIZE / 2) + adjX, top + int(TILESIZE / 2) + adjY
    DISPLAYSURF.blit(textSurf, textRect)


def makeText(text, color, bgcolor, top, left):
    textSurf = BASICFONT.render(text, True, color, bgcolor)
    textRect = textSurf.get_rect()
    textRect.topleft = (top, left)
    return (textSurf, textRect)


def drawBoard(board, message):
    DISPLAYSURF.fill(BGCOLOR)
    if message:
        textSurf, textRect = makeText(message, MESSAGECOLOR, BGCOLOR, 5, 5)
        DISPLAYSURF.blit(textSurf, textRect)

    for tilex in range(BOARDWIDTH):
        for tiley in range(BOARDHEIGHT):
            if board[tilex][tiley] != BLANK:
                drawTile(tilex, tiley, board[tilex][tiley])

    left, top = getLeftTopOfTile(0, 0)
    width = BOARDWIDTH * TILESIZE + BOARDWIDTH - 1
    height = BOARDHEIGHT * TILESIZE + BOARDHEIGHT - 1
    pygame.draw.rect(DISPLAYSURF, BORDERCOLOR, (left - 5, top - 5, width + 10, height + 10), 4)

    DISPLAYSURF.blit(RESET_SURF, RESET_RECT)
    DISPLAYSURF.blit(NEW_SURF, NEW_RECT)
    DISPLAYSURF.blit(SOLVE_SURF, SOLVE_RECT)


def slideAnimation(board, direction, message, animationSpeed):
    # Анимация плавного скольжения плитки
    blankx, blanky = getBlankPosition(board)
    if direction == UP:
        tilex = blankx
        tiley = blanky + 1
    elif direction == DOWN:
        tilex = blankx
        tiley = blanky - 1
    elif direction == LEFT:
        tilex = blankx + 1
        tiley = blanky
    elif direction == RIGHT:
        tilex = blankx - 1
        tiley = blanky

    drawBoard(board, message)
    baseSurf = DISPLAYSURF.copy()

    # Очищаем плитку, которая будет двигаться
    moveLeft, moveTop = getLeftTopOfTile(tilex, tiley)
    pygame.draw.rect(DISPLAYSURF, BGCOLOR, (moveLeft, moveTop, TILESIZE, TILESIZE))

    for i in range(0, TILESIZE, animationSpeed):
        # Рисуем скользящую плитку в промежуточных положениях
        adjustX, adjustY = 0, 0
        if direction == UP:
            adjustY = -i
        elif direction == DOWN:
            adjustY = i
        elif direction == LEFT:
            adjustX = -i
        elif direction == RIGHT:
            adjustX = i

        DISPLAYSURF.blit(baseSurf, (0, 0))
        drawTile(tilex, tiley, board[tilex][tiley], adjustX, adjustY)
        pygame.display.update()
        FPSCLOCK.tick(FPS)


def generateNewPuzzle(numSlides):
    # Создает новую головоломку путем случайного перемешивания (numSlides ходов назад)
    sequence = []
    board = getStartingBoard()
    drawBoard(board, '')
    pygame.display.update()
    pygame.time.wait(500)  # пауза перед перемешиванием

    lastMove = None
    for i in range(numSlides):
        move = getRandomMove(board)
        # Избегаем совершения противоположного хода для эффективности перемешивания
        while (move == UP and lastMove == DOWN) or \
                (move == DOWN and lastMove == UP) or \
                (move == LEFT and lastMove == RIGHT) or \
                (move == RIGHT and lastMove == LEFT):
            move = getRandomMove(board)

        slideAnimation(board, move, 'Generating new puzzle...', int(TILESIZE / 3))
        makeMove(board, move)
        sequence.append(move)
        lastMove = move
    return (board, sequence)


def resetAnimation(board, allMoves):
    # Сбрасывает головоломку в исходное состояние, проигрывая ходы в обратном порядке
    reversedMoves = []
    for move in reversed(allMoves):
        if move == UP:
            reversedMoves.append(DOWN)
        elif move == DOWN:
            reversedMoves.append(UP)
        elif move == LEFT:
            reversedMoves.append(RIGHT)
        elif move == RIGHT:
            reversedMoves.append(LEFT)

    for move in reversedMoves:
        slideAnimation(board, move, '', int(TILESIZE / 2))
        makeMove(board, move)


if __name__ == '__main__':
    main()