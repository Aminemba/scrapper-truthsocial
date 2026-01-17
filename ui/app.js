document.addEventListener('DOMContentLoaded', () => {
    const feedContainer = document.getElementById('feed');

    if (!rawData || !rawData.posts) {
        feedContainer.innerHTML = '<div class="error">No data available</div>';
        return;
    }

    renderFeed(rawData.posts);
});

function renderFeed(posts) {
    const feedContainer = document.getElementById('feed');

    posts.forEach(post => {
        const postElement = createPostElement(post);
        feedContainer.appendChild(postElement);
    });
}

function createPostElement(post) {
    const article = document.createElement('article');
    article.className = 'post-card';

    // Format Post Content (Convert URLs to links)
    const formattedContent = linkify(post.content_text || '');

    // Format Date
    const dateOptions = { month: 'short', day: 'numeric', hour: '2-digit', minute: '2-digit' };
    const dateStr = new Date(post.created_at).toLocaleDateString('en-US', dateOptions);

    // Extract media from content (if any direct image links) or use specific logic
    // For this dataset, sometimes media is in the "content_text" as a link.
    // We'll perform a simple check for image extensions in the content text to display them.
    const contentWithMedia = extractMedia(formattedContent);


    article.innerHTML = `
    <div class="post-header">
      <div class="avatar">${post.handle ? post.handle[0].toUpperCase() : 'U'}</div>
      <div class="user-info">
        <div class="display-name">Donald J. Trump <span class="username">@${post.handle || 'realDonaldTrump'}</span></div>
        <div class="time-ago">${dateStr}</div>
      </div>
    </div>
    <div class="post-content">
      ${contentWithMedia.html}
    </div>
    ${contentWithMedia.mediaHtml}
    <div class="post-metrics">
      <div class="metric-item" title="Replies">
        <svg class="metric-icon" viewBox="0 0 24 24"><path d="M12 2C6.48 2 2 6.48 2 12c0 1.54.36 2.98 1 4.28L1 23l6.72-2c1.3.64 2.74 1 4.28 1 1.76 0 3.4-.41 4.88-1.14a9.98 9.98 0 0 0 0-17.72A9.95 9.95 0 0 0 12 2z"></path></svg>
        <span>${formatNumber(post.replies_count)}</span>
      </div>
      <div class="metric-item" title="Reblogs">
        <svg class="metric-icon" viewBox="0 0 24 24"><path d="M19 7v4H5.83l3.58-3.59L8 6l-6 6 6 6 1.41-1.41L5.83 13H21V7h-2z"></path></svg>
        <span>${formatNumber(post.reblogs_count)}</span>
      </div>
      <div class="metric-item" title="Likes">
        <svg class="metric-icon" viewBox="0 0 24 24"><path d="M12 21.35l-1.45-1.32C5.4 15.36 2 12.28 2 8.5 2 5.42 4.42 3 7.5 3c1.74 0 3.41.81 4.5 2.09C13.09 3.81 14.76 3 16.5 3 19.58 3 22 5.42 22 8.5c0 3.78-3.4 6.86-8.55 11.54L12 21.35z"></path></svg>
        <span>${formatNumber(post.favourites_count)}</span>
      </div>
    </div>
  `;

    // Render Comments if any exist
    if (post.comments && post.comments.length > 0) {
        const commentsSection = document.createElement('div');
        commentsSection.className = 'comments-section';

        // Toggle Button
        const toggleBtn = document.createElement('div');
        toggleBtn.className = 'comment-toggle';
        toggleBtn.innerHTML = `<span>View ${post.comments.length} relevant comments</span>`;

        const commentsList = document.createElement('div');
        commentsList.className = 'comments-list hidden';

        // Populate comments
        post.comments.forEach(comment => {
            // Check for MEDIA in comments (common in this dataset)
            let commentText = comment.content_text || '';
            let commentMedia = '';

            if (commentText.startsWith('MEDIA:')) {
                const url = commentText.replace('MEDIA:', '').trim();
                commentText = '';
                commentMedia = `<div class="post-media"><img src="${url}" loading="lazy" alt="Comment Media"></div>`;
            }

            const commentEl = document.createElement('div');
            commentEl.className = 'comment';
            commentEl.innerHTML = `
        <div class="comment-avatar">${comment.author_display_name ? comment.author_display_name[0].toUpperCase() : '?'}</div>
        <div class="comment-body">
          <div class="comment-header">
            <span class="comment-author">${comment.author_display_name || comment.author_username}</span>
            <span class="time-ago">${new Date(comment.created_at).toLocaleDateString()}</span>
          </div>
          <div class="comment-text">${linkify(commentText)}</div>
          ${commentMedia}
        </div>
      `;
            commentsList.appendChild(commentEl);
        });

        toggleBtn.addEventListener('click', () => {
            const isHidden = commentsList.classList.contains('hidden');
            commentsList.classList.toggle('hidden');
            toggleBtn.innerHTML = isHidden
                ? `<span>Hide comments</span>`
                : `<span>View ${post.comments.length} relevant comments</span>`;
        });

        commentsSection.appendChild(toggleBtn);
        commentsSection.appendChild(commentsList);
        article.appendChild(commentsSection);
    }

    return article;
}

// Helpers
function formatNumber(num) {
    if (num >= 1000000) return (num / 1000000).toFixed(1) + 'M';
    if (num >= 1000) return (num / 1000).toFixed(1) + 'K';
    return num;
}

function linkify(text) {
    if (!text) return '';
    // Basic URL regex
    const urlRegex = /(https?:\/\/[^\s]+)/g;
    return text.replace(urlRegex, url => `<a href="${url}" target="_blank" style="color: var(--primary-color); text-decoration: none;">${url}</a>`);
}

function extractMedia(htmlContent) {
    // Very basic check for images in the text content usually from direct links
    // This dataset seems to separate media or have it in text.
    // We'll return the content as is, but if we wanted to embed, we'd regex for .jpg/.png
    // For now, let's keep it simple: links are links.

    // NOTE: The dataset shows "MEDIA: URL" patterns in comments, but for main posts
    // it doesn't seem to explicitly have a media attachment field other than what might be in content.
    // However, looking at the JSON, there are no "media_attachments" keys in the main post object,
    // but some comments have them.

    return { html: htmlContent, mediaHtml: '' };
}
