"""Training data for StudyBot's intent classifier, generated from templates and slot fillers.

About 25 intents x 25-40 templates x random slot values, plus typo noise. Fillers cover many subjects (not just the demo
courses) so the classifier learns sentence shape instead of memorising topic words.
"""
import random

TOPICS = ["graph traversal", "sql joins", "normalization", "recursion", "linked lists", "organic chemistry", "thermodynamics", "calculus", "python decorators",
          "agile", "design patterns", "big-o", "hash tables", "cell biology", "world war 2", "macroeconomics", "linear algebra", "trees", "sorting", "indexing",
          "uml diagrams", "testing", "photosynthesis", "vectors", "dynamic programming", "react hooks", "tcp ip", "essay writing", "spanish verbs", "acid",
          "binary search", "stacks and queues", "er modelling", "requirements", "organic mechanisms", "probability", "newton's laws", "the cold war"]
COURSES = ["database systems", "data structures", "dsa", "software engineering", "physics", "chemistry", "maths", "biology", "history", "economics", "spanish", "networks", "ai", "statistics"]
CONCEPTS = ["normalization", "a primary key", "acid", "a binary search tree", "big o notation", "hash tables", "dijkstra's algorithm", "scrum", "unit testing", "indexing",
            "the singleton pattern", "a foreign key", "bfs", "dfs", "recursion", "uml", "refactoring", "merge sort", "a join", "a transaction", "continuous integration",
            "a linked list", "entropy", "mitosis", "supply and demand", "a derivative", "polymorphism", "tcp", "overfitting", "photosynthesis"]
DURS = ["20 minutes", "45 mins", "1 hour", "an hour", "90 min", "2 hours", "half an hour", "30 minutes", "1.5 hours", "25 min", "3 hrs", "15 minutes", "40 mins", "2h", "1h30"]
SCORES = ["80", "65%", "92", "45", "7/10", "18/20", "100", "58 percent", "73", "9/10", "88%", "34"]
DATES = ["tomorrow", "today", "friday", "next monday", "in 3 days", "on 12 dec", "in 2 weeks", "2026-12-20", "tonight", "next week", "sunday", "on the 20th of december", "wednesday", "in 5 days"]
TITLES = ["finish the database assignment", "read chapter 4", "submit lab report", "prepare presentation slides", "write essay draft", "revise past papers", "email the professor",
          "finish problem set 3", "hand in coursework", "buy a calculator", "book the library room", "complete the group project", "practice past exam questions", "do the maths homework"]
QA = [("what is a primary key", "a unique id for each row"), ("define polymorphism", "many forms through one interface"), ("capital of france", "paris"),
      ("what does acid stand for", "atomicity consistency isolation durability"), ("bfs uses", "a queue"), ("mitochondria", "the powerhouse of the cell"), ("derivative of x squared", "2x")]

T = {
    "greet": ["hi", "hello", "hey", "hey there", "good morning", "good evening", "good afternoon", "yo", "hiya", "hello there", "hey studybuddy", "hi bot", "morning", "sup", "hello again", "hey buddy", "heya", "howdy", "hi there studybot", "greetings"],
    "goodbye": ["bye", "goodbye", "see you later", "see ya", "goodnight", "good night", "i'm done for today", "that's all for now", "talk later", "catch you later", "i'm off", "signing off", "cya", "see you tomorrow", "bye for now", "i'm heading out", "gotta go", "ttyl"],
    "thanks": ["thanks", "thank you", "thank you so much", "cheers", "great thanks", "appreciate it", "that helps", "thanks a lot", "thx", "ty", "awesome thanks", "perfect thank you", "that's really helpful", "nice one thanks", "many thanks", "brilliant thanks", "much appreciated", "ta", "ta very much", "nice, cheers mate", "thanks buddy"],
    "help": ["help", "what can you do", "how do i use you", "show me the commands", "what can i ask you", "what are your features", "help me", "how does this work", "list your abilities", "what do you do", "i need help using this", "what can studybot do", "can you show me what you can do", "give me a list of things i can ask", "how can you help me", "what commands do you know", "how do i get started with you", "how do i talk with this bot", "what should i say to you", "how do i interact with you"],
    "who_are_you": ["who are you", "what's your name", "what is your name", "are you a robot", "are you an ai", "who made you", "are you a real person", "what are you", "tell me about yourself", "introduce yourself", "are you human", "who built you", "what should i call you", "are you a bot or a person"],
    "smalltalk": ["how are you", "how are you doing", "what's up", "tell me a joke", "say something funny", "are you there", "you're funny", "lol", "haha", "how's your day", "you are awesome", "i like you", "make me laugh", "got any jokes", "how is it going", "you're smart", "that's cool", "nice", "do you ever sleep", "what's the weather like", "i'm bored", "wow"],
    "log_session": [
        "i studied {topic} for {dur}", "studied {topic} {dur}", "log {dur} of {topic}", "just finished {dur} on {topic}", "spent {dur} revising {topic}", "add a study session {topic} {dur}",
        "i did {dur} of {topic} today", "worked on {topic} for {dur}", "record {dur} studying {topic}", "had a {dur} session on {topic}", "i revised {topic} yesterday for {dur}",
        "reviewed {topic} for {dur} this morning", "put in {dur} on {topic}", "log study {topic}", "i just studied {topic}", "i've been going over {topic} for {dur}", "{dur} on {topic} done",
        "log a session: {topic}, {dur}", "i read about {topic} for {dur}", "practised {topic} for {dur}", "revision of {topic} {dur} logged please", "record that i studied {topic}",
        "add {dur} to {topic}", "i studied for {dur}", "i did some {topic} revision", "finished studying {topic}", "i've done {dur} of revision", "track {dur} of {topic} study time", "can you log {dur} for {topic}",
        "i crammed {topic} for {dur}", "went through {topic} notes for {dur}", "{topic} study session {dur}"],
    "log_quiz": [
        "i scored {score} on the {topic} quiz", "got {score} in my {topic} test", "{topic} quiz result {score}", "log a quiz {topic} score {score}", "took a {topic} quiz and got {score}",
        "my {topic} mock test score was {score}", "i got {score} on {topic} practice questions", "scored {score} on {topic}", "quiz score for {topic}: {score}", "just did a quiz on {topic}, {score}",
        "add a quiz result of {score} for {topic}", "i got {score} on the {topic} test", "record my {topic} quiz: {score}", "mock exam on {topic}, scored {score}", "got {score} for {topic} in the quiz",
        "log my test mark {score} {topic}", "i did a {topic} past paper and got {score}", "i just scored {score} in {topic}", "self test on {topic} gave me {score}", "quiz on {topic} finished with {score}",
        "i passed the {topic} quiz with {score}", "my result in the {topic} quiz was {score}", "{topic} test: {score}", "my {topic} mark came back as {score}", "practice test {topic} {score}"],
    "undo_last": [
        "undo my last session", "delete the last session i logged", "i logged that by mistake", "remove my last entry", "that session was wrong remove it", "undo that", "oops delete the last log",
        "cancel the last session", "take back the last session i added", "i made a mistake with the last log", "remove the session i just logged", "scrap the last session", "undo the last study log",
        "that was the wrong session, delete it", "revert my last log"],
    "plan_today": [
        "what should i study today", "what's on my plan for today", "plan my day", "what do i need to study now", "give me today's study plan", "what's next", "what should i work on",
        "today's schedule", "what's my plan", "tell me what to study", "i have {dur} free what should i study", "i don't know what to study", "what do i study first", "what's the priority today",
        "what should i do now", "help me decide what to study", "what is on the agenda today", "show me today's sessions", "i'm free for {dur} what's best to revise", "what's my study plan for today",
        "what should i revise tonight", "what topic should i do next", "which topic should i study right now", "suggest what to study", "what's on today"],
    "plan_week": [
        "show my weekly plan", "plan for this week", "what's my schedule for the next 7 days", "study plan for the week", "weekly schedule", "what do i have planned this week",
        "show the plan for the rest of the week", "give me the week ahead", "show me the next few days of study", "what's the plan for the coming days", "weekly timetable please",
        "plan my week", "what am i studying this week", "this week's study schedule", "show my 7 day plan", "lay out my week", "what does my week look like"],
    "readiness": [
        "how ready am i for {topic}", "what's my readiness", "am i ready for the exam", "how prepared am i", "readiness score for {course}", "how well do i know {topic}",
        "what are my weakest topics", "which topics am i worst at", "what's my strongest subject", "am i prepared for {course}", "where am i weak", "how ready am i",
        "how confident should i be about {course}", "which topic needs the most work", "what's my weakest area", "am i going to pass {course}", "how's my readiness for {topic}",
        "what's my readiness for {course}", "tell me my weak spots", "which subjects am i best at", "how prepared am i for the {course} exam", "what's my best topic", "am i ready for {topic}",
        "how likely am i to pass {course}", "rank my topics by readiness"],
    "exam_countdown": [
        "when is my next exam", "how many days until my exam", "exam dates", "countdown to {course} exam", "when's the {course} test", "how long until finals", "upcoming exams",
        "which exam is first", "how many days left until {course}", "when are my exams", "what exams do i have coming up", "how soon is the {course} exam", "days remaining until my exams",
        "show my exam schedule", "when do i sit {course}", "how long do i have until the exam", "time left before the {course} exam", "list my exams"],
    "due_reviews": [
        "what should i review", "which topics are fading", "what's due for review", "what am i forgetting", "anything i need to revise", "topics due for revision", "spaced repetition reminders",
        "what needs a refresher", "what's overdue for review", "which topics should i revisit", "show me what's slipping", "what do i need to go over again", "what's due for revision today",
        "remind me what to revise", "what have i not looked at in a while", "which topics have i neglected", "show reviews due", "what's getting rusty"],
    "progress": [
        "how many hours did i study this week", "what's my streak", "how much did i study today", "show my progress", "am i meeting my weekly goal", "study stats", "how long have i studied",
        "how many days in a row have i studied", "what's my study time this week", "how am i doing against my goal", "total hours studied", "show me my stats", "how much have i studied",
        "did i hit my weekly target", "how many sessions have i logged", "what's my current streak", "how many hours so far this week", "show my study summary", "how's my study time"],
    "add_task": [
        "add a task {title} due {date}", "remind me to {title} by {date}", "new assignment {title} {date}", "i need to {title} {date}", "create a todo {title}", "add deadline {title} on {date}",
        "task: {title}, due {date}", "put {title} on my list for {date}", "add high priority task {title} {date}", "schedule {title} for {date}", "add a reminder to {title} {date}",
        "i have to {title} by {date}", "new task {title}", "add {title} to my to do list for {date}", "create an assignment called {title} due {date}", "set a deadline: {title} {date}",
        "urgent task {title} {date}", "add a low priority task: {title}", "don't forget to {title} {date}", "make a task to {title} by {date}", "add homework {title} due {date}", "note that i must {title} {date}"],
    "list_tasks": [
        "what are my tasks", "show my to do list", "what's due this week", "list deadlines", "what assignments do i have", "any upcoming deadlines", "show my homework", "what's overdue",
        "pending tasks", "show my tasks", "what do i have to hand in", "what's on my to do list", "list my assignments", "what deadlines are coming up", "do i have anything due soon",
        "open tasks please", "what tasks are left", "tell me my deadlines", "what's due tomorrow", "what work is outstanding"],
    "complete_task": [
        "mark {title} as done", "i finished {title}", "complete the task {title}", "tick off {title}", "done with {title}", "{title} is complete", "i've completed {title}", "check off {title}",
        "mark the {title} task complete", "i handed in the {title}", "{title} is done", "finished the task {title}", "set {title} to done", "i did the {title} task", "that's {title} done"],
    "delete_task": [
        "delete the task {title}", "remove {title} from my tasks", "cancel the {title} deadline", "get rid of task {title}", "delete {title} from my list", "remove the {title} task",
        "drop the task {title}", "i don't need to {title} anymore, delete it", "erase the {title} task", "scrap the {title} assignment"],
    "add_course": [
        "add a course called {course} exam on {date}", "new course {course}", "create course {course} with exam {date}", "i'm taking {course} the exam is on {date}", "add subject {course}",
        "add a new course {course}", "start a course named {course}", "create a subject called {course} exam {date}", "register the course {course}", "i've enrolled in {course} with an exam on {date}",
        "add module {course}", "new class {course} exam {date}", "set up a course for {course}", "add {course} as a course"],
    "add_topic": [
        "add topic {topic} to {course}", "new topic {topic} in {course}", "add {topic} under {course}", "create a topic called {topic} for {course}", "add a topic {topic} to my {course} course",
        "put {topic} in {course} as a topic", "i need a new topic {topic} for {course}", "add chapter {topic} to {course}", "new topic: {topic} ({course})", "include {topic} in {course}",
        "create topic {topic} under {course}", "add a unit called {topic} to {course}"],
    "add_card": [
        "flashcard: {q} = {a}", "make a flashcard {q} => {a}", "add card {q} :: {a}", "new flashcard q: {q} a: {a}", "create a card: {q} | {a}", "flashcard {q} => {a}", "add a flashcard: {q} = {a}",
        "card: {q} | {a}", "save this as a flashcard: {q} => {a}", "make a card q: {q} a: {a}", "new card {q} = {a}", "add flashcard {q} :: {a}", "flash card: {q} => {a}", "create flashcard {q} | {a}"],
    "quiz_me": [
        "quiz me", "test me", "ask me some questions", "let's practice flashcards", "drill me on {course}", "start a quiz", "give me a flashcard", "i want to practise", "revise with flashcards",
        "quiz me on {topic}", "test my knowledge", "let's do some flashcards", "ask me a question", "start flashcards", "i want to be tested", "can you quiz me", "practice questions please",
        "test me on {course}", "flashcard time", "drill me", "let's review my cards", "grill me on {topic}", "give me a pop quiz", "run a flashcard session", "start revision cards"],
    "explain": [
        "explain {concept}", "what is {concept}", "define {concept}", "what does {concept} mean", "tell me about {concept}", "can you help me understand {concept}", "how does {concept} work",
        "what's {concept}", "i don't understand {concept}", "give me a quick explanation of {concept}", "explain {concept} simply", "what is meant by {concept}", "describe {concept}",
        "can you explain {concept} to me", "what exactly is {concept}", "break down {concept} for me", "teach me {concept}", "i need a definition of {concept}", "{concept} explained", "help me with {concept}",
        "what are the key points about {concept}", "why do we use {concept}", "what's the idea behind {concept}"],
    "study_tips": [
        "how can i focus better", "give me a study tip", "how to study effectively", "what is the pomodoro technique", "tips for memorising", "how do i stop procrastinating",
        "best way to revise for exams", "how to remember more", "how many breaks should i take", "tips for exam preparation", "how should i study", "what's the best study method",
        "how do i concentrate", "advice on revising", "how can i memorise things faster", "any study advice", "how do i beat distractions", "what is active recall", "how does spaced repetition work",
        "how do i learn faster", "tips to retain information", "how to prepare for finals", "how do i get better at studying", "does sleep help memory"],
    "motivation": [
        "i'm so tired", "i can't be bothered", "i feel overwhelmed", "i'm stressed about exams", "motivate me", "i don't feel like studying", "i'm burnt out", "exams are scaring me",
        "i want to give up", "i'm anxious", "i'm so behind", "i can't focus today", "i hate studying", "i feel like i'm failing", "i'm worried i'll fail", "i have no motivation", "everything feels too much",
        "i'm dreading the exam", "cheer me up", "i need encouragement", "i'm exhausted and have so much to do", "i keep putting things off and feel bad", "i am scared of failing my exams"],
    "rules": [
        "what are the rules", "what are the 6 rules", "why can't i log more hours", "explain the limits", "what restrictions apply", "why was my task rejected", "show the system rules",
        "what are the study limits", "list the validation rules", "why did it refuse my session", "what is the daily limit", "how many tasks can i have per day", "what's the maximum study time",
        "why can't i add a task", "tell me about the business rules", "what constraints does the app have", "why can't i log a future session", "what rules does studybuddy enforce"],
}


def _fill(t: str, rng: random.Random) -> str:
    q, a = rng.choice(QA)
    return t.format(topic=rng.choice(TOPICS), course=rng.choice(COURSES), dur=rng.choice(DURS), score=rng.choice(SCORES), date=rng.choice(DATES), title=rng.choice(TITLES),
                    concept=rng.choice(CONCEPTS), q=q, a=a)


def _noise(s: str, rng: random.Random) -> str:
    if len(s) < 6:
        return s
    i = rng.randrange(1, len(s) - 1)
    kind = rng.random()
    if kind < 0.4:
        return s[:i] + s[i + 1:]                     # dropped letter
    if kind < 0.7:
        return s[:i] + s[i + 1] + s[i] + s[i + 2:]   # swapped letters
    return s[:i] + s[i] * 2 + s[i + 1:]              # doubled letter


def build(per_template: int = 6, seed: int = 7) -> tuple[list[str], list[str]]:
    rng = random.Random(seed)
    xs, ys = [], []
    for intent, templates in T.items():
        for t in templates:
            n = per_template if "{" in t else 2
            for _ in range(n):
                s = _fill(t, rng)
                r = rng.random()
                if r < 0.25:
                    s = s.lower()
                elif r < 0.30:
                    s = s.upper()
                if rng.random() < 0.25:
                    s = _noise(s, rng)
                if rng.random() < 0.15:
                    s += rng.choice(["", "!", " please", " thanks", "?", " :)"])
                xs.append(s)
                ys.append(intent)
    return xs, ys
