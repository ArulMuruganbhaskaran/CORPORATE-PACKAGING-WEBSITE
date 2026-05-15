const fs = require('fs');

const files = [
  'index.html',
  'products.html',
  'product-detail.html',
  'process.html',
  'sourcing.html'
];

const emojiMap = {
  "🛒": "<i class=\"fa-solid fa-cart-shopping\"></i>",
  "🏭": "<i class=\"fa-solid fa-industry\"></i>",
  "♻️": "<i class=\"fa-solid fa-recycle\"></i>",
  "🖱️": "<i class=\"fa-solid fa-computer-mouse\"></i>",
  "🌾": "<i class=\"fa-solid fa-seedling\"></i>",
  "💪": "<i class=\"fa-solid fa-shield-halved\"></i>",
  "💰": "<i class=\"fa-solid fa-indian-rupee-sign\"></i>",
  "📐": "<i class=\"fa-solid fa-ruler-combined\"></i>",
  "🌱": "<i class=\"fa-solid fa-leaf\"></i>",
  "⚡": "<i class=\"fa-solid fa-bolt\"></i>",
  "🌍": "<i class=\"fa-solid fa-globe\"></i>",
  "💧": "<i class=\"fa-solid fa-droplet\"></i>",
  "🏅": "<i class=\"fa-solid fa-medal\"></i>",
  "📘": "<i class=\"fa-brands fa-facebook-f\"></i>",
  "📸": "<i class=\"fa-brands fa-instagram\"></i>",
  "💼": "<i class=\"fa-brands fa-linkedin-in\"></i>",
  "🐦": "<i class=\"fa-brands fa-twitter\"></i>",
  "📍": "<i class=\"fa-solid fa-location-dot\"></i>",
  "📧": "<i class=\"fa-solid fa-envelope\"></i>",
  "📞": "<i class=\"fa-solid fa-phone\"></i>",
  "🏢": "<i class=\"fa-solid fa-building\"></i>",
  "💬": "<i class=\"fa-solid fa-comment-dots\"></i>",
  "👋": "",
};

for (const file of files) {
  let content = fs.readFileSync(file, 'utf8');
  
  // Add font awesome
  if (!content.includes('font-awesome')) {
    content = content.replace(
      '<link rel="stylesheet" href="styles.css">',
      '<link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.4.0/css/all.min.css">\n  <link rel="stylesheet" href="styles.css">'
    );
  }

  // Replace emojis
  for (const [emoji, replacement] of Object.entries(emojiMap)) {
    // using regex with global flag to replace all
    const regex = new RegExp(emoji, 'g');
    content = content.replace(regex, replacement);
  }

  // Also remove specific stars: ★★★★★ -> 5 text or star icons
  content = content.replace(/★★★★★/g, '<i class="fa-solid fa-star" style="color:#f59e0b;"></i>'.repeat(5));
  
  // Handle some specific check marks if any: ✓
  // content = content.replace(/✓/g, '<i class="fa-solid fa-check"></i>'); // Keeping text checkmarks as they are clean

  fs.writeFileSync(file, content, 'utf8');
  console.log(`Updated ${file}`);
}
