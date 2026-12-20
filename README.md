<!--
The pictures are built from the files in content/.

name and the lines under the name: content/profile.json
  name, studies, bio, and reflection. They are drawn into assets/profile/header-words.svg only.
account links under the portrait: content/profile.json, the links list
  label is the words beside the icon. url is where a click goes.
  Type the account there. The icon files in assets/profile/icons stay as they are.
  Facebook, GitHub, and LinkedIn are separate pictures, so a click opens url
  instead of opening the picture file.
one project per object, in order: content/projects.json
  image is a PNG or SVG in assets/planets
  imageSide is "left" or "right"
  badge is PERSONAL or TEAM. url and action set the destination and link label.
  description, detail, and tags are the words on the card
stack icons: drop an .svg or .png into assets/stacks, then rebuild.
  name them 01-something.svg, 02-something.svg to set the order
quotes, one per line: content/quotes.txt
  a credit after an em dash is kept in the file and left off the picture
usernames: content/stats.json
  github_username is already set
  leetcode_username and duolingo_username stay empty until you fill them
  with no Duolingo username, the lower number counts up by one each day

Pushing a change in content/ redraws the pictures on GitHub.
The picture address changes with the words, so the page does not keep the old drawing.
-->

<table cellspacing="0" cellpadding="0">
<tr>
<td width="37%" align="center" valign="top">
<img src="assets/profile/star-portrait.svg?v=f7bec763" alt="Star portrait of Alyanna Marie Miñoza" width="100%">
<a href="https://facebook.com/your-account"><img align="absmiddle" src="assets/profile/icons/facebook.svg" width="32" height="32" alt="Facebook"><img align="absmiddle" src="assets/profile/icons/facebook-label.svg" height="32" alt="Facebook"></a><br>
<a href="https://github.com/alyyyyyanna"><img align="absmiddle" src="assets/profile/icons/github.svg" width="32" height="32" alt="GitHub"><img align="absmiddle" src="assets/profile/icons/github-label.svg" height="32" alt="Github"></a><br>
<a href="www.linkedin.com/in/alyanna-miñoza-30818a345"><img align="absmiddle" src="assets/profile/icons/linkedin.svg" width="32" height="32" alt="LinkedIn"><img align="absmiddle" src="assets/profile/icons/linkedin-label.svg" height="32" alt="LinkedIn"></a>
</td>
<td width="63%" valign="top">
<img src="assets/profile/header-words.svg" alt="Alyanna Marie Miñoza. Second-year BS Computer Science student at UP Cebu. I'm a writer at heart and a curious learner who enjoys exploring new things. Outside of coding, I spend my time reading, writing, listening to music, watching movies, and doing crochet and other needlework. Someday, I hope to bring hardware and software together to make everyday life a little easier. Whenever growing up feels a little too complicated, I find myself returning to The Little Prince. Sometimes, seeing the world through the eyes of a child is all it takes to realize that things don't always have to be so complicated." width="100%">
</td>
</tr>
</table>

<br>

<p align="center">
  <img src="assets/profile/tagline.svg" alt="code that tells a story" width="100%">
</p>

<p align="center">
  <img src="assets/profile/stack-field.svg" alt="stack" width="100%">
</p>

<p align="center">
  <img src="assets/profile/projects-label.svg" alt="projects" width="100%">
</p>

<p align="center">
  <a href="https://gridora-sudoku.vercel.app"><img src="assets/profile/cards/gridora.svg" alt="Gridora Play six Sudoku variants, from Classic to Samurai. Save a board for later or print it as an A4 worksheet. I built a puzzle generator that checks for a single solution. TypeScript, JavaScript, HTML, CSS Play Gridora" width="100%"></a>
</p>
<p align="center">
  <a href="https://github.com/ralphchr/Kanto-Life"><img src="assets/profile/cards/kanto-life.svg" alt="Kanto Life Spend Christmas break on a Filipino neighborhood street, collecting pogs and playing Patintero before curfew. I built the Patintero minigame and tested its rules and rewards. C++17, GDScript, Godot 4 View on GitHub" width="100%"></a>
</p>
<p align="center">
  <a href="https://github.com/Wardoooo/TeamYesh"><img src="assets/profile/cards/teamyesh.svg" alt="Pisonet From Hell A satirical Piso WiFi simulator by TeamYesh. Spend virtual pesos on internet time, then lose it to ads and CAPTCHAs. I worked on the landing page, access portal and CAPTCHA challenges. JavaScript, HTML, CSS, Chrome Extension View on GitHub" width="100%"></a>
</p>
<p align="center">
  <a href="https://github.com/BigGaming321/fivenightsatyupi"><img src="assets/profile/cards/five-nights-at-yupi.svg" alt="Five Nights at Yupi A collaborative game project written in C++. I created visual assets for the game. C++, Game Art View on GitHub" width="100%"></a>
</p>

<table>
<tr>
<td width="58%" valign="top">
<img src="assets/profile/activity.svg?v=bb6c3795" alt="activity" width="100%">
</td>
<td width="42%" valign="top">
<img src="assets/profile/quote.svg?v=f9593421" alt="A quote that changes every day" width="100%">
</td>
</tr>
</table>
